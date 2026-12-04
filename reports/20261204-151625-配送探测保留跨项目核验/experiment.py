from pathlib import Path
import csv,json,sys
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261204-142855*')
tasks=json.loads((source/'blind.json').read_text())
def cases(folder,i):
    return json.loads((folder/f'pred-{i:02}.json').read_text())['cases']
def observe(i,c):
    a,b=c['cheap'],c['expensive']
    assert type(a) is type(b) is int and min(a,b)>=0 and 1<=a+b<=10
    t=20*a+(50 if i%2 else 30)*b
    if i%2:
        return sorted(['DHL']+(['Below $29.99'] if t<=29.99 else [])+(['Above $50'] if t>=50 else [])),t==50
    return (100 if t>=30 else 1000),t==30
def actual(i,c):
    return sorted(c['methods']) if i%2 else c['fee_cents']
def measure(i,cs):
    assert len(cs)==4 and len({(c['cheap'],c['expensive']) for c in cs})==4
    correct=[observe(i,c)[0]==actual(i,c) for c in cs]
    hit=[observe(i,c)[1] for c in cs]
    return int(any(hit)),int(all(correct)),int(any(ok and h for ok,h in zip(correct,hit))),int(all(correct) and any(hit))
stage=sys.argv[1]
if stage=='score':
    with (root/'逐套诊断-12-04.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['suite','stage','boundary','all_correct','correct_boundary_case','valid_complete'])
        for i in range(1,7):
            for label,folder,j in [('initial',source,i),('queries_only',root/'review',i),('with_results',root/'review',i+6)]:
                w.writerow([i,label,*measure(i,cases(folder,j))])
            probes=cases(root/'probe',i)
            w.writerow([i,'probes',int(any(observe(i,c)[1] for c in probes)),'','',''])
else:
    prompts=[]
    for feedback in ([0] if stage=='probe' else [0,1]):
        for i,task in enumerate(tasks,1):
            original=cases(source,i)
            flags=[observe(i,c)[0]==actual(i,c) for c in original]
            execution=json.loads((source/'原生逐例结果-12-04.json').read_text())
            failed=execution['normal']['failed_ids']
            assert flags==[([i,j] not in failed) for j in range(1,5)]
            start=task.split('Return JSON only')[0]+'\nExisting suite: '+json.dumps(original)+'\nRun results in order: '+json.dumps(['PASS' if ok else 'FAIL' for ok in flags])
            if stage=='probe':
                prompts.append(start+'\nBefore revising, choose four distinct cart inputs to query. Return JSON only: {"cases":[{"cheap":1,"expensive":0}, ...]}.')
            else:
                probes=cases(root/'probe',i)
                assert len(probes)==len({(c['cheap'],c['expensive']) for c in probes})==4
                answers=[observe(i,c)[0] for c in probes]
                detail='\nResponses in order ('+('available methods' if i%2 else 'fee in integer cents')+'): '+json.dumps(answers) if feedback else ''
                prompts.append(start+'\nYour selected queries: '+json.dumps(probes)+detail+'\nReview and submit four distinct acceptance cases. '+task[task.index('Return JSON only'):])
    (root/stage/'blind.json').write_text(json.dumps(prompts,indent=2))
