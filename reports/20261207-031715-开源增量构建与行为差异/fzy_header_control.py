"""Exercise the real fzy Make dependency repair with an ordinary controlled scoring limit."""
import argparse
import json
from pathlib import Path

from build_compare import HERE, artifact, exported, sandbox

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("repo",type=Path)
p.add_argument("work",type=Path)
args=p.parse_args()
args.work.mkdir()
parent,fixed="28195b3a","f0618935"
cases={str(length):"a"+"x"*(length-2)+"z" for length in (31,32,33,34,64)}


def build(root):
    run=sandbox(root,["make","--no-print-directory","CC=gcc","fzy"])
    assert run.returncode==0,run.stderr
    return run.stdout.splitlines()


def observe(root):
    r=sandbox(root,["./fzy","-j","1","-s","-e","az"],"\n".join(cases.values())+"\n")
    assert r.returncode==0,r.stderr
    return r.stdout.splitlines()


result={}
for label,commit in (("old_rules",parent),("upstream_repaired",fixed),("clean_without_repair",parent)):
    root=args.work/label
    exported(args.repo,commit,root)
    if label!="clean_without_repair":
        build(root)
        pre=observe(root)
    else:
        pre=None
    path=root/"src/match.h"
    before=path.read_text()
    assert before.count("#define MATCH_MAX_LEN 1024")==1
    path.write_text(before.replace("#define MATCH_MAX_LEN 1024","#define MATCH_MAX_LEN 32"))
    compiled=build(root)
    result[label]={"pre_change":pre,"after":observe(root),"build_commands":compiled,"artifact":artifact(root,"fzy")}
assert result["old_rules"]["pre_change"]==result["old_rules"]["after"]
assert result["old_rules"]["after"]!=result["clean_without_repair"]["after"]
assert result["upstream_repaired"]["after"]==result["clean_without_repair"]["after"]
(HERE/"fzy真实依赖修复的受控验收-12-07.json").write_text(json.dumps(result,indent=2)+"\n")
for kind,row in result.items():
    print(kind,row["after"])
