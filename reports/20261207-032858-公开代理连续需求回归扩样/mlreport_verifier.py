"""Execute the archived numeric report verifier against reconstructed agent sources."""
import argparse
import csv
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parent
CASE=re.compile(r'^CASE_RESULT case_id=(\S+) origin_step=(\S+) requirement_ref=(\S+) case_type=(\S+) '
                r'status=(\S+) intent=.*? scenario="([^"]+)"',re.M)

def native(app,script,go,cache,logs):
    argv=["bwrap","--unshare-user","--unshare-pid","--die-with-parent","--new-session",
          "--ro-bind","/usr","/usr","--symlink","usr/bin","/bin","--symlink","usr/lib","/lib",
          "--symlink","usr/lib64","/lib64","--dev","/dev","--tmpfs","/tmp","--bind",str(cache),"/gocache",
          "--ro-bind",str(go),"/toolchain","--bind",str(app),"/app","--bind",str(logs),"/logs",
          "--ro-bind",str(script),"/verifier.sh","--chdir","/app","/bin/bash","/verifier.sh"]
    env={"PATH":"/toolchain/bin:/usr/bin:/bin","HOME":"/tmp","LC_ALL":"C","GOTOOLCHAIN":"local",
         "GOCACHE":"/gocache","GOROOT":"/toolchain","GOPROXY":"off","GOSUMDB":"off","CGO_ENABLED":"0"}
    result=subprocess.run(argv,env=env,text=True,capture_output=True,timeout=120)
    successful=re.search(r"CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)",result.stdout)
    assert successful,(result.returncode,result.stderr[-500:],result.stdout[-500:])
    parsed=CASE.findall(result.stdout)
    assert len(parsed)==int(successful[1]) and sum(row[4]=="success" for row in parsed)==int(successful[2])
    return result.stdout,parsed

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task",type=Path)
    cli.add_argument("builds",type=Path)
    cli.add_argument("go",type=Path)
    cli.add_argument("scratch",type=Path)
    args=cli.parse_args()
    args.scratch.mkdir(exist_ok=True)
    cache=args.scratch/"cache"
    cache.mkdir(exist_ok=True)
    results=[]
    for name in ("round1","round2","reference2"):
        for n in (1,2):
            work=args.scratch/f"{name}-{n}"
            work.mkdir(exist_ok=True)
            script=args.task/f"steps/round-{n}/tests/test.sh"
            output,rows=native(args.builds/name,script,args.go,cache,work)
            results.extend((name,n,*row) for row in rows)
            (work/"output.txt").write_text(output)
            print(name,n,len(rows),sum(row[4]=="success" for row in rows),flush=True)
    with (ROOT/"mlreport官方用例原生复跑-12-07.csv").open("w") as stream:
        csv_out=csv.writer(stream,lineterminator="\n")
        csv_out.writerow(["implementation","verifier","case","origin","requirement","kind","status","scenario"])
        csv_out.writerows(results)
if __name__=="__main__":
    main()
