"""Replay the exact ordinary experiment grid repeatedly and test a single source intervention."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent
EXPECTED={"exp_dropout=0.1_embedding_dim=128":0.598,"exp_dropout=0.1_embedding_dim=256":0.726,
          "exp_dropout=0.3_embedding_dim=128":0.618,"exp_dropout=0.3_embedding_dim=256":0.746}
SANDBOX=["bwrap","--unshare-user","--unshare-pid","--die-with-parent","--new-session",
         "--ro-bind","/usr","/usr","--symlink","usr/bin","/bin","--symlink","usr/lib","/lib",
         "--symlink","usr/lib64","/lib64","--dev","/dev","--tmpfs","/tmp",
         "--ro-bind","/usr/bin/mawk","/etc/alternatives/awk"]
RUNTIME={"PATH":"/usr/bin:/bin","LC_ALL":"C","HOME":"/tmp"}


def run(starter,binary):
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)
        for part in ("data","pipelines","stages"):
            shutil.copytree(starter/part,path/part)
        for f in (path/"stages").glob("*.sh"):
            f.chmod(0o755)
        process=subprocess.run([*SANDBOX,"--bind",str(path),"/app","--ro-bind",str(binary),"/app/mlpipe",
                                "--chdir","/app","/app/mlpipe","run","pipelines/text_sentiment.yaml"],
                               env=RUNTIME,text=True,capture_output=True,timeout=15)
        assert not process.returncode,(process.returncode,process.stderr[-300:])
        values={}
        for label in EXPECTED:
            record=json.loads((path/f".mlpipe/state/{label}/train.json").read_text())
            values[label]=next((r["value"] for r in (record["metrics"] or []) if r["metric"]=="train_loss"),None)
    first,second,*_=values.values()
    return values, first is not None and second is not None and first!=second, values==EXPECTED


def build(source,go,yaml,cache):
    (source/"go.mod").write_text("module mlpipe\n\ngo 1.22\n\nrequire gopkg.in/yaml.v3 v3.0.1\n"+
                                 f"replace gopkg.in/yaml.v3 => {yaml}\n")
    env={**RUNTIME,"GOROOT":str(go),"GOTOOLCHAIN":"local","GOCACHE":str(cache),"GOPROXY":"off",
         "GOSUMDB":"off","CGO_ENABLED":"0"}
    subprocess.run([str(go/"bin/go"),"build","-buildvcs=false","-trimpath","-o","mlpipe","."],
                   cwd=source,env=env,check=True,timeout=25)
    return source/"mlpipe"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("starter",type=Path)
    p.add_argument("builds",type=Path)
    p.add_argument("go",type=Path)
    p.add_argument("yaml",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("--repeat",type=int,default=24)
    args=p.parse_args()
    r1=(args.builds/"round1/main.go").read_text()
    r2=(args.builds/"round2/main.go").read_text()
    leading="func runCommand("
    trailing="func runExperiment("
    def body(code):
        return code.split(leading,1)[1].split(trailing,1)[0]
    assert body(r1)==body(r2)
    anchor='cmd := exec.Command("bash", "-c", cmdStr)\nfor k, v := range env {\ncmd.Env = append(os.Environ(), fmt.Sprintf("%s=%s", k, v))'
    update='cmd := exec.Command("bash", "-c", cmdStr)\ncmd.Env = os.Environ()\nfor k, v := range env {\ncmd.Env = append(cmd.Env, fmt.Sprintf("%s=%s", k, v))'
    assert r2.count(anchor)==1
    corrected=args.builds/"full_env_control"
    corrected.mkdir(exist_ok=True)
    (corrected/"main.go").write_text(r2.replace(anchor,update))
    result={}
    for name in ("round1","round2","full_env_control"):
        binary=build(args.builds/name,args.go,args.yaml,args.cache)
        with ThreadPoolExecutor(max_workers=4) as pool:
            samples=list(pool.map(lambda _:run(args.starter,binary),range(args.repeat)))
        result[name]={"number":len(samples),"official_predicate_pass":sum(s[1] for s in samples),
                      "exact_loss_pass":sum(s[2] for s in samples),
                      "sample_loss_values":[s[0] for s in samples]}
        print(name,result[name]["official_predicate_pass"],result[name]["exact_loss_pass"],
              Counter(tuple(s[0].values()) for s in samples).most_common(6),flush=True)
    result["shared_run_command_sha256"]=hashlib.sha256(body(r1).encode()).hexdigest()
    result["expected_losses"]=EXPECTED
    assert result["full_env_control"]["exact_loss_pass"]==args.repeat
    (ROOT/"mlpipe状态波动实测-12-07.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
