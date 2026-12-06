"""Build fixed OSS revisions incrementally and from scratch in isolated local directories."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
RANGES = {
    "fzy": ("eb4cbd4", "f061893", ("fzy",), "fzy"),
    "chibicc": ("c0f0614", "90d1f7f", ("chibicc",), "chibicc"),
    "cJSON": ("d44b594", "c680fae", ("static",), "libcjson_utils.a"),
}
SANDBOX = ["bwrap","--unshare-user","--unshare-pid","--die-with-parent","--new-session",
           "--ro-bind","/usr","/usr","--symlink","usr/bin","/bin","--symlink","usr/lib","/lib",
           "--symlink","usr/lib64","/lib64","--dev","/dev","--tmpfs","/tmp"]
ENV = {"PATH":"/usr/bin:/bin","LC_ALL":"C","HOME":"/tmp"}


def git(repo, *args):
    return subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True).stdout.decode()


def exported(repo, commit, folder):
    folder.mkdir()
    archive=subprocess.run(["git","-C",str(repo),"archive",commit],capture_output=True,check=True,timeout=20)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout),mode="r:") as pkg:
        pkg.extractall(folder,filter="data")
    # Archive timestamps belong to the old commit, whereas copied changed files must look new to make.
    for f in folder.rglob("*"):
        if f.is_file():
            f.touch()


def sandbox(path, args, data=None):
    return subprocess.run([*SANDBOX,"--bind",str(path),"/project","--chdir","/project",*args],
                          env=ENV,input=data,text=True,capture_output=True,timeout=50)


def artifact(path, name):
    binary = path/name
    if not binary.exists():
        return ""
    if name.endswith(".a"):
        return hashlib.sha256(binary.read_bytes()).hexdigest()
    # Removing debug sections avoids path metadata being mistaken for work product differences.
    with tempfile.TemporaryDirectory() as scratch:
        dest=Path(scratch)/"stripped"
        subprocess.run(["objcopy","--strip-debug","--remove-section=.note.gnu.build-id",str(binary),str(dest)],check=True,capture_output=True)
        return hashlib.sha256(dest.read_bytes()).hexdigest()


def commit_update(repo,parent,commit,source,dest):
    changed=git(repo,"diff","--no-renames","--name-only","-z",parent,commit).split("\0")
    for change in changed:
        if not change:
            continue
        new,old=source/change,dest/change
        if new.is_file():
            old.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(new,old)
            old.chmod(new.stat().st_mode & 0o777)
        elif new.is_dir():
            continue
        elif old.is_file() or old.is_symlink():
            old.unlink()
    return " ".join(change for change in changed if change)


def recorded_compile(run):
    return " | ".join(line.strip() for line in run.stdout.splitlines() if re.search(r"(^|\s)(?:cc|gcc)\s",line))


def evaluate(item):
    project,repo,commit,parent,make_targets,target,base = item
    path=base/project/commit[:12]
    path.mkdir(parents=True)
    inc,clean=path/"incremental",path/"clean"
    exported(repo,parent,inc)
    exported(repo,commit,clean)
    args=["make","--no-print-directory","CC=gcc",*make_targets]
    prior=sandbox(inc,args)
    modified=commit_update(repo,parent,commit,clean,inc)
    incremental=sandbox(inc,args) if prior.returncode==0 else None
    fresh=sandbox(clean,args)
    for label,run in (("parent",prior),("incremental",incremental),("clean",fresh)):
        if run is not None:
            (path/f"{label}.log").write_text(run.stdout+run.stderr)
    inc_hash=artifact(inc,target) if incremental and incremental.returncode==0 else ""
    clean_hash=artifact(clean,target) if fresh.returncode==0 else ""
    if project=="cJSON":
        inc_main=artifact(inc,"libcjson.a") if inc_hash else ""
        clean_main=artifact(clean,"libcjson.a") if clean_hash else ""
    else:
        inc_main=inc_hash
        clean_main=clean_hash
    print(project,commit[:8],prior.returncode,incremental.returncode if incremental else None,
          fresh.returncode,bool(inc_hash and clean_hash and inc_hash!=clean_hash),flush=True)
    return {"project":project,"commit":commit,"parent":parent,"changed_files":modified,
            "parent_build":prior.returncode,"incremental_build":incremental.returncode if incremental else "",
            "clean_build":fresh.returncode,"incremental_artifact":inc_hash,"clean_artifact":clean_hash,
            "incremental_main_artifact":inc_main,"clean_main_artifact":clean_main,
            "incremental_compile":recorded_compile(incremental) if incremental else "",
            "clean_compile":recorded_compile(fresh)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("repositories",type=Path)
    p.add_argument("builds",type=Path)
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument("--output",type=Path,default=HERE/"逐提交构建结果-12-07.csv")
    options=p.parse_args()
    tasks=[]
    for project,(start,end,targets,target) in RANGES.items():
        repo=options.repositories/project
        for commit in git(repo,"rev-list","--reverse","--topo-order",f"{start}..{end}").splitlines():
            parent=git(repo,"rev-parse",f"{commit}^").strip()
            tasks.append((project,repo,commit,parent,targets,target,options.builds))
    with ThreadPoolExecutor(max_workers=options.jobs) as pool:
        rows=list(pool.map(evaluate,tasks))
    with options.output.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__=="__main__":
    main()
