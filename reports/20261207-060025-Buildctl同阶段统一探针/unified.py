"""Replay the same eight Buildctl probes on all five eligible delivery pairs."""
import argparse
import csv
import importlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
NATIVE_FOLDERS = [
    '20261207-054136-Buildctl留出样本有限复跑',
    '20261207-054600-Buildctl筛查阴性对照',
    '20261207-055504-Buildctl环境变量与循环诊断归因',
]
STAGES = ('old','new')
OLD_CASES = ('selection','diamond','diamond_no_cache','env','cache','cycle')
NEW_CASES = ('imports','missing_var')


def load(name,directory,file):
    spec=importlib.util.spec_from_file_location(name,directory/file)
    module=importlib.util.module_from_spec(spec)
    sys.path.insert(0,str(directory))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def init_sources(diagnostics):
    a,b,c=(diagnostics / folder for folder in NATIVE_FOLDERS)
    return (load('positive_qwen',a,'replay.py'),load('negative_trials',b,'replay_negative.py'),
            load('positive_glm',c,'replay.py'))


def find_input(extracted,row):
    paths=[d/row['verifier_path'] for d in extracted if (d/row['verifier_path']).is_file()]
    assert len(paths)==1
    return paths[0].parents[2], next(d for d in extracted if (d/row['verifier_path']).is_file())


def recover(sources,source_roots,project,entry,work,sdk,deps):
    qwen,negative,glm=sources
    trial_steps,extract=find_input(source_roots,entry)
    model=entry['model']
    if model not in ('qwen3.7-max','glm-5.1'):
        records=negative.recover(extract,project,entry,work,sdk,deps,ROOT/'归档依赖哈希-12-07.txt')
        return {k:r['source_sha256'] for k,r in records.items()}
    if model=='qwen3.7-max':
        before,after,_=qwen.recover(trial_steps)
    else:
        work.mkdir(parents=True)
        before,after,_=glm.recover(work,sdk,deps,trial_steps)
    out={}
    for stage,source in zip(STAGES,(before,after),strict=True):
        path=work/stage
        path.mkdir(parents=True)
        (path/'main.go').write_text(source)
        shutil.copy2(project/'environment/app/go.mod',path/'go.mod')
        shutil.copy2(ROOT/'归档依赖哈希-12-07.txt',path/'go.sum')
        glm.check(qwen.scoped(work,sdk,deps,['/bin/sh','-c',f'cd {stage} && /go/bin/go build -o buildctl .']))
        out[stage]=qwen.sha(source.encode())
    return out


def shallow(case,result):
    if case=='cache':
        return all(x['exit']==0 for x in result['rows'])
    return result['exit']==(1 if case in ('cycle','missing_var') else 0)


def execute(project,source_roots,sdk,deps,diagnostics):
    qwen,negative,glm=sources=init_sources(diagnostics)
    file=project/'steps/round-2/tests/test.sh'
    generic=qwen.fixtures(file)
    env=glm.parse_inputs(file)
    records=[]
    with (ROOT/'冻结的五组交付-12-07.csv').open(newline='') as f:
        trials=list(csv.DictReader(f))
    assert len(trials)==5
    with tempfile.TemporaryDirectory() as d:
        for trial in trials:
            work=Path(d)/trial['model']
            evidence={'trial':trial['trial'],'model':trial['model'],'screen':int(trial['older_pass_then_fail'])>0}
            evidence['source']=recover(sources,source_roots,project,trial,work,sdk,deps)
            cases=[]
            for stage in STAGES:
                for case in (*OLD_CASES,*NEW_CASES):
                    for i in range(1,4):
                        if case=='diamond_no_cache':
                            res=negative.run_diamond_without_cache(work,stage,i,generic,sdk,deps)
                        elif case in ('selection','diamond','imports'):
                            res=qwen.evaluate(stage,case,i,work,generic,sdk,deps)
                        else:
                            res=glm.observe(stage,case,i,work,env[case],sdk,deps)
                        res['exit_gate']=shallow(case,res)
                        cases.append(res)
            evidence['probes']=cases
            records.append(evidence)
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('diagnostics','project','sdk','module','output'):
        p.add_argument(name,type=Path)
    p.add_argument('extracted',type=Path,nargs='+')
    a=p.parse_args()
    results=execute(a.project.resolve(),[d.resolve() for d in a.extracted],
                    a.sdk.resolve(),a.module.resolve(),a.diagnostics.resolve())
    a.output.write_text(json.dumps(results,indent=2)+'\n')
