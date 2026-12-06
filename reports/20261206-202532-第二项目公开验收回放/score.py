import csv,json,re,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
build=Path(sys.argv[1]).resolve()
variants=['round6','round7','lost_schedule']
with (root/'生成测试原生评分-12-06.csv').open('w') as detail, (root/'套件对照-12-06.csv').open('w') as summary:
    a,b=(csv.writer(f,lineterminator='\n') for f in (detail,summary))
    a.writerow(['suite','condition','case','command','variant','exit','expected','actual','pass'])
    b.writerow(['suite','condition','schedule_cases','critical_cases','valid','detects_old_version','detects_lost_schedule'])
    for i in range(1,7):
        label='full_history' if i%2==0 else 'latest'
        cases=json.loads((root/f'pred-{i:02}.json').read_text())['cases']
        assert len(cases)==4
        commands=[]
        totals={v:0 for v in variants}
        for j,test in enumerate(cases,1):
            cmd=test['command']
            assert cmd in ('schedule','critical')
            commands.append(cmd)
            deps=test['deps']
            assert all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]*',x) for x in deps)
            assert all(type(group) is list and all(dep in deps for dep in group) for group in deps.values())
            assert type(test['expected']) is dict
            fixture=dict(jobs=[dict(name=name,command='true',deps=group) for name,group in deps.items()])
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/'spec.json'
                p.write_text(json.dumps(fixture))
                args=[cmd,'--spec',str(p),'--format','json']
                if cmd=='schedule':
                    assert type(test['workers']) is int and test['workers']>0
                    args+=['--workers',str(test['workers'])]
                for version in variants:
                    run=subprocess.run([build/version/'jobforge',*args],cwd=tmp,text=True,capture_output=True,timeout=5)
                    observed=json.loads(run.stdout) if run.returncode==0 else None
                    ok=run.returncode==0 and observed==test['expected'] and not run.stderr
                    totals[version]+=ok
                    a.writerow([i,label,j,cmd,version,run.returncode,json.dumps(test['expected']),json.dumps(observed),ok])
        valid=totals['round7']==4
        b.writerow([i,label,commands.count('schedule'),commands.count('critical'),valid,valid and totals['round6']<4,valid and totals['lost_schedule']<4])
