"""Compare ordinary public interfaces of both artifacts built from each real commit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path

from build_compare import HERE, sandbox

FZY_CANDIDATES = "src/config.c\nsrc/match.c\nscore.txt\nMakefile\nsource/cache.c\nFEATURE.md\n"
FZY_INPUTS = {"candidates_prefix":"src","segment_order":"sc","case_insensitive":"case",
              "empty_query":"","no_match":"zzzzz","exact":"Makefile",
              "boundary":"s/co","single":"c"}
C_PROGRAMS = {
    "ordinary_arithmetic": "int main(void) {int s=0; for(int i=1;i<6;i++)s+=i; return s==15?0:1;}\n",
    "nested_calls": "int add(int a,int b){return a+b;} int dbl(int a){return a*2;} int main(void){return dbl(add(2,3))==10?0:1;}\n",
    "compound_assignment": "int main(void){int n=1; int p=(n+=4); return n==5&&p==5?0:1;}\n",
    "struct_copy": "struct P{int x,y;}; int main(void){struct P q={3,4}, p={1,2}; p=q; return p.x==3&&p.y==4?0:1;}\n",
    "conditional_struct_member": "struct P{int x,y;}; int main(void){struct P p={1,2}, q={3,4}; return ((1?p:q).y==2)?0:1;}\n",
    "assignment_struct_member": "struct P{int x,y;}; int main(void){struct P p={1,2}, q={3,4}; return ((p=q).y==4)?0:1;}\n",
    "aligned_struct": "struct __attribute__((aligned(16))) P{int n;}; int main(void){return sizeof(struct P)==16?0:1;}\n",
    "packed_struct": "struct __attribute__((packed)) P{char c; int n;}; int main(void){return sizeof(struct P)==5?0:1;}\n",
}
CJSON_PROGRAM = r"""
#include "cJSON.h"
#include "cJSON_Utils.h"
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
    if (argc != 2) return 3;
    const char *mode = argv[1];
    cJSON *object = cJSON_Parse("{\"z\":4,\"a\":{\"b\":true},\"empty\":[],\"b\":0}");
    if (!object) return 2;
    cJSON *value = object;
    if (!strcmp(mode,"sort")) cJSONUtils_SortObject(object);
    if (!strcmp(mode,"pointer")) value = cJSONUtils_GetPointer(object,"/a/b");
    if (!strcmp(mode,"version")) { puts(cJSON_Version()); cJSON_Delete(object); return 0; }
    if (!strcmp(mode,"merge")) {
        cJSON *patch=cJSON_Parse("{\"z\":8,\"a\":{\"q\":1}}");
        object = cJSONUtils_MergePatch(object,patch);
        value=object;
        cJSON_Delete(patch);
    }
    char *output=cJSON_PrintUnformatted(value);
    if (!output) { cJSON_Delete(object); return 2; }
    puts(output);
    cJSON_free(output);
    cJSON_Delete(object);
    return 0;
}
"""


def record(result):
    return [result.returncode,result.stdout,result.stderr]


def cases(folder, project):
    if project=="fzy":
        for name,query in FZY_INPUTS.items():
            yield name,{"execute":record(sandbox(folder,["./fzy","-j","1","-s","-e",query],FZY_CANDIDATES))}
    elif project=="chibicc":
        for name,program in C_PROGRAMS.items():
            (folder/"probe.c.input").write_text(program)
            cmd=["./chibicc","-x","c","-o","probe.exe","probe.c.input"]
            build=sandbox(folder,cmd)
            row={"compile":record(build)}
            if build.returncode==0:
                row["execute"]=record(sandbox(folder,["./probe.exe"]))
            yield name,row
    else:
        (folder/"probe.c.input").write_text(CJSON_PROGRAM)
        build=sandbox(folder,["gcc","-x","c","probe.c.input","-x","none","libcjson_utils.a","libcjson.a","-lm","-o","probe.exe"])
        for mode in ("parse","sort","pointer","merge","version"):
            row={"compile":record(build)}
            if build.returncode==0:
                row["execute"]=record(sandbox(folder,["./probe.exe",mode]))
            yield mode,row


def compare(task):
    base,row=task
    project,commit=row["project"],row["commit"]
    root=base/project/commit[:12]
    before=dict(cases(root/"incremental",project))
    after=dict(cases(root/"clean",project))
    assert before.keys()==after.keys()
    results=[]
    for name,inc in before.items():
        clean=after[name]
        results.append({"project":project,"commit":commit,"probe":name,"incremental":inc,"clean":clean,
                        "same":inc==clean,"clean_executed":"execute" in clean})
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("builds",type=Path)
    p.add_argument("--csv",type=Path,default=HERE/"逐提交构建结果-12-07.csv")
    p.add_argument("--out",type=Path,default=HERE/"逐提交功能对照-12-07.json")
    p.add_argument("--jobs",type=int,default=4)
    args=p.parse_args()
    with args.csv.open() as stream:
        rows=[(args.builds,row) for row in csv.DictReader(stream)
              if row["incremental_build"]=="0" and row["clean_build"]=="0"]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        observations=[probe for group in pool.map(compare,rows) for probe in group]
    args.out.write_text(json.dumps(observations,ensure_ascii=False,indent=2)+"\n")
    for project in ("fzy","chibicc","cJSON"):
        block=[r for r in observations if r["project"]==project]
        print(project,"revisions",len({r["commit"] for r in block}),"comparisons",len(block),
              "clean_executed",sum(r["clean_executed"] for r in block),
              "different",sum(not r["same"] for r in block),flush=True)


if __name__=="__main__":
    main()
