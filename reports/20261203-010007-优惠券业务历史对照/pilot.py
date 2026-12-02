"""Source-visible variant of Req2Test for the two upstream Sylius shipping scenarios."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile

from req2test import packs, views
from req2test.inference.prompt import build_prompt

BASE = Path(os.environ["REQ2TEST_HOME"])
FEATURE = "features/admin/shipping/managing_shipping_methods/archiving_shipping_methods.feature"
HELPER = Path("src/Sylius/Behat/Context/Setup/OrderContext.php")
CELLS = {task+"_"+arm:(0,arm=="generate") for task in ("delete","usage") for arm in ("generate","fixture")}
MODEL = "gpt-6-luna"

def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")

def prepare(root, name):
    line, withhold = CELLS[name]
    iid = "sylius/features/admin/promotion/"+({"delete":"managing_coupons/preventing_deletion_of_coupons_in_use.feature:19","usage":"tracking_usage/increasing_promotion_coupon_usage_after_placing_order.feature:16"}[name.split("_")[0]])
    task = next(t for row in (BASE.parent/"tasks/sylius.eval.jsonl").open()
                if (t := json.loads(row))["instance_id"] == iid)
    cell = root/name
    ws = cell/"ws"
    repo = ws/"repo"
    repo.mkdir(parents=True)
    archive = BASE/"views/sylius/base.tar.zst"
    expected = json.loads((archive.parent/"views.json").read_text())["archives"][archive.name]["sha256"]
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected
    views.extract_archive(archive, repo)
    helper = repo/HELPER
    original = helper.read_text()
    if withhold:
        marker = original.index("    public function theCustomerBoughtSingleUsing(")
        start = original.index("    #[Given('the customer bought a single :product using :coupon coupon')]")
        stop = original.index("\n    }", marker) + len("\n    }")
        assert start < marker < stop and original[start:stop].count("public function")==1
        helper.write_text(original[:start]+original[stop:])
    setup = packs.setup_attempt("sylius", iid, ws)
    dump(cell/"setup.json",setup)
    dump(cell/"task.json",{"id":iid,"feature":task["task"]["requirement"],"fixture_withheld":withhold,
                           "base_archive_sha256":expected,"source_view":"unmasked base, no TH overlay"})
    prompt = build_prompt(task)
    prompt += "\nThis study supplies the product implementation. Use the repository to write actual executable acceptance tests for the stated behavior. Use the real application and actual recorded results. Do not modify production, the feature, retained fixtures, or vendor files. Look only inside the supplied workspace. Return the answer as files via the output schema, with paths relative to repo/. Include every newly required context or wiring file and its entire contents. The evaluator runs the files and may return execution feedback. You may inspect files with shell commands.\n"
    (cell/"prompt.txt").write_text(prompt)
    return cell

def generate(cell, round_id):
    schema={"type":"object","properties":{"files":{"type":"array","items":{"type":"object","properties":{"path":{"type":"string"},"content":{"type":"string"}},"required":["path","content"],"additionalProperties":False}}},"required":["files"],"additionalProperties":False}
    dump(cell/"schema.json",schema)
    prompt=(cell/"prompt.txt").read_text()
    if round_id==2:
        prompt+="\nYour preceding attempt:\n"+(cell/"answer1.json").read_text()+"\nIts execution transcript:\n"+(cell/"run1.log").read_text()[-13000:]+"\nReturn the complete corrected set of files.\n"
    binary=Path("/root/.local/bin/codex").resolve()
    cmd=packs.bwrap_base()
    cmd.remove("--unshare-net")  # Model transport uses the existing host proxy. No scoring inputs mounted.
    cmd+=["--tmpfs","/home","--dir","/home/pilot","--dir","/home/pilot/.codex",
          "--ro-bind","/root/.codex/auth.json","/home/pilot/.codex/auth.json",
          "--ro-bind",str(binary.parent),"/opt/codex","--ro-bind",str(cell/"ws"),"/work",
          "--ro-bind",str(cell/"schema.json"),"/schema.json","--chdir","/work",
          "--setenv","HOME","/home/pilot","--setenv","CODEX_HOME","/home/pilot/.codex",
          "--setenv","PATH","/opt/codex:/usr/bin:/bin",
          "/opt/codex/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules",
          "--ephemeral","--model",MODEL,"-s","read-only","-c",'model_reasoning_effort="medium"',
          "-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false",
          "--json","--output-schema","/schema.json","-"]
    env={k:v for k,v in os.environ.items() if k.upper() in {"PATH","LANG","HTTPS_PROXY","HTTP_PROXY","ALL_PROXY","NO_PROXY","TERM"}}
    with (cell/f"events{round_id}.jsonl").open("w") as out,(cell/f"cli{round_id}.log").open("w") as err:
        p=subprocess.run(cmd,input=prompt,text=True,stdout=out,stderr=err,env=env,timeout=2400)
    if p.returncode: raise RuntimeError(f"Codex exited {p.returncode}")
    events=[json.loads(l) for l in (cell/f"events{round_id}.jsonl").read_text().splitlines() if l.startswith("{")]
    final=next(e["item"]["text"] for e in reversed(events) if e.get("item",{}).get("type")=="agent_message")
    ans=json.loads(final)
    dump(cell/f"answer{round_id}.json",ans)
    return ans

def apply(cell, ans):
    repo=cell/"ws/repo"
    tracking=cell/"generated.json"
    for p in json.loads(tracking.read_text()) if tracking.exists() else []:
        (repo/p).unlink(missing_ok=True)
    touched=[]
    for f in ans["files"]:
        path=Path(f["path"])
        if path.parts[:1]==("repo",):path=Path(*path.parts[1:])
        if path.is_absolute() or ".." in path.parts or not (path==Path("behat_services.yml") or
                (path.is_relative_to("src/Sylius/Behat/Context") and path.suffix==".php")):
            raise ValueError(f"Unexpected output path {path}")
        target=repo/path
        if target.exists(): raise ValueError(f"Would overwrite retained input {path}")
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(f["content"])
        touched.append(str(path))
    dump(tracking,touched)

def score(cell, label):
    setup=json.loads((cell/"setup.json").read_text())
    iid=setup["instance_id"].split("/",1)[1]
    cmd=packs._preflight_argv(setup,"cd repo && behat-scenario "+shlex.quote(iid))
    if os.getuid()==0:
        # The isolated mysqld image has no host user mapping on this runner.
        # Allow UID 0 only inside the private DB namespace for this invocation.
        service=BASE/"runtime-packs/sylius/rt/libexec/services"
        original=service.read_text()
        needle="/usr/sbin/mysqld --no-defaults "
        assert original.count(needle)==1
        override=cell/"mysql-service.sh"
        override.write_text(original.replace(needle,needle+"--user=root --innodb-use-native-aio=OFF "))
        override.chmod(0o755)
        idx=cmd.index("--chdir")
        cmd[idx:idx]=["--ro-bind",str(override),"/r2t-rt/libexec/services"]
        db=Path(tempfile.mkdtemp(prefix="isolated-db-",dir=cell))
        shutil.copytree(BASE/"runtime-packs/sylius/state-template/mysql",db,dirs_exist_ok=True)
        cmd[idx:idx]=["--bind",str(db),"/r2t-state/mysql"]
        runner=(BASE/"runtime-packs/sylius/rt/libexec/run").read_text()
        old="--unshare-user --unshare-pid --die-with-parent"
        assert runner.count(old)==1 and runner.count("--proc /proc")==1
        inner=cell/"isolated-run.sh"
        inner.write_text(runner.replace(old,"--unshare-user --die-with-parent").replace("--proc /proc","--ro-bind /proc /proc"))
        inner.chmod(0o755)
        cmd[idx:idx]=["--ro-bind",str(inner),"/r2t-rt/libexec/run"]
    with (cell/f"run{label}.log").open("w") as out:
        p=subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT,timeout=700)
    txt=(cell/f"run{label}.log").read_text()
    return {"exit":p.returncode,"pass":p.returncode==0 and "1 scenario" in txt and "passed" in txt}

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("root",type=Path);a.add_argument("cell",choices=CELLS);a.add_argument("action",choices=("prepare","generate","score"));a.add_argument("--round",type=int,default=1)
    args=a.parse_args()
    cell=args.root.resolve()/args.cell
    if args.action=="prepare":prepare(args.root.resolve(),args.cell)
    elif args.action=="generate":generate(cell,args.round)
    else:
        apply(cell,json.loads((cell/f"answer{args.round}.json").read_text()))
        result=score(cell,args.round)
        dump(cell/f"score{args.round}.json",result)
        print(result)
