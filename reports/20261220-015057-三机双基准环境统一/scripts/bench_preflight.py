"""Read-only validation of the pinned benchmark environment on this server."""
import argparse, hashlib,json,os,sys
from pathlib import Path

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(manifest, dataset="all", only=None):
    import docker
    doc=json.loads(manifest.read_text())
    home=Path.home()/"Baxxhy/BugReproduce"
    os.environ.pop("DOCKER_CONTEXT",None)
    os.environ["DOCKER_HOST"]=doc["docker_host"]
    client=docker.from_env(timeout=900)
    try:
        info=client.info()
        if info["DockerRootDir"]!=doc["docker_root"]:
            raise RuntimeError("DockerRootDir mismatch: "+info["DockerRootDir"])
        current={t:item["Id"] for item in client.api.images(all=True) for t in (item.get("RepoTags") or [])}
    finally:
        client.close()
    errors=[]
    for file,expected in doc["files"].items():
        p=home/file
        if not p.is_file() or digest(p)!=expected:
            errors.append({"file":file,"reason":"missing or changed"})
    count=0
    for ds in ["tdd","swt"]:
        if dataset not in (ds,"all"):continue
        rows=doc["cases"][ds]
        if len(rows)!={"tdd":449,"swt":276}[ds]:raise RuntimeError("Incomplete manifest "+ds)
        data=json.loads((home/doc["datasets"][ds]).read_text())
        if len(data)!=len(rows) or {r["instance_id"] for r in data}!=set(rows):raise RuntimeError("Dataset mismatch "+ds)
        for row in data:
            i=row["instance_id"]
            if only and i!=only:continue
            count+=1
            frozen=rows[i]
            if current.get(frozen["tag"])!=frozen["image"]:
                errors.append({"dataset":ds,"id":i,"reason":"image missing or moved","tag":frozen["tag"]})
            for k in ("base_commit","patch","test_patch"):
                if hashlib.sha256(row[k].encode()).hexdigest()!=frozen["hashes"][k]:
                    errors.append({"dataset":ds,"id":i,"reason":"changed "+k})
    if not count:raise RuntimeError("Unknown instance")
    return {"host":doc["host"],"checked":count,"files":len(doc["files"]),"issues":errors}

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--dataset",choices=["tdd","swt","all"],default="all")
    a.add_argument("--instance")
    args=a.parse_args()
    result=check(Path(__file__).with_name("bench_manifest.json"),args.dataset,args.instance)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    sys.exit(bool(result['issues']))
