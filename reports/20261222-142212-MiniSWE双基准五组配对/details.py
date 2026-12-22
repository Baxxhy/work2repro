from collections import Counter
from chain import *
from model import save
import hashlib
events=[];decisions=[];signatures=[]
for k in keys:
    for a in ['B0','B1','D1','D2','Full','D1R']:
        p=Path('.runs',k,a)
        for f in sorted(p.glob('calls/*/request.json'),key=lambda x:int(x.parent.name)):
            req=read(f);q=f.with_name('result.json')
            r=read(q) if q.exists() else {}
            assert req['model']=='gpt-6-luna' and req['effort']=='medium'
            events.append(dict(task=k,arm=a,idx=f.parent.name,model=req['model'],effort=req['effort'],header=int(bool(r)),seconds=r.get('elapsed',''),tokens=r.get('tokens',''),input_sha=hashlib.sha256(f.with_name('input').read_bytes()).hexdigest()))
        if a not in ('D1','D2','Full'):continue
        for phase in ('before','after'):
            f=p/(phase+'.json')
            if not f.exists():continue
            t=read(f)
            for e in t['trace']['calls']:
                def sha(v):return hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest()
                ids=[x['relation'] for x in t['links'] if any(e['id'] in b['ids'] for b in x['bindings'])]
                signatures.append(dict(task=k,arm=a,phase=phase,idx=e['id'],entry=e['entry'],case_sha=sha(e['case']),input_sha=sha(e['args']),out_sha=sha(e['output']),state_sha=sha(e['after']),assert_lines=json.dumps(e['checks']),links=json.dumps(ids),outcome=t['trace']['outcomes'].get(e['case'])))
        if a in ('Full','D2'):
            count=0
            for f in p.glob('calls/*/input'):
                count+=int(f.read_text().startswith('Independently predict'))
            decisions.append(dict(task=k,arm=a,blind=count))
write('分轮用量',events);write('实际调用',signatures);write('独立复核',decisions)
print('requests',len(events),'success',sum(x['header'] for x in events),'tokens',sum(x['tokens'] or 0 for x in events))
print('blind',Counter(x['arm'] for x in decisions if x['blind']))
print('strict TE',[(r['task'],r['arm']) for r in scores if r['bench']=='TE' and int(r['hit']) and not int(r['strict'])])
for a in ['D1','Full']:
 print('final',a,[(r['task'],r['kind'],r['quote']) for r in rels if r['arm']==a and int(r['final_bindings'])])
