from pathlib import Path
import json,random
root=Path(__file__).resolve().parent
def folder(prefix):
    path,=root.parent.glob(prefix+'*')
    return path
def cases(path,i):
    return json.loads((path/f'pred-{i:02}.json').read_text())['cases']
prompts=[]
records=[]
for project,p,q,n in [('Oscar','20261204-144516','20261204-150441',9),('Sylius','20261204-142855','20261204-151625',6)]:
    src=folder(p)
    orig=json.loads((src/'blind.json').read_text())
    for arm in range(2):
        for i in range(1,n+1):
            pool={}
            for c in cases(src,i)+cases(folder(q)/'review',arm*n+i):
                if 'methods' in c:c['methods']=sorted(c['methods'])
                pool[json.dumps(c,sort_keys=True)]=c
            opts=list(pool.values())
            random.Random(153026+len(records)).shuffle(opts)
            job=0
            if len(opts)>4:
                req=orig[i-1]
                req=req.split('Write one compact')[0] if project=='Oscar' else req.split('Feature: ')[1].split('Return JSON')[0]
                prompt=req+'\nSelect exactly four candidate tests with distinct inputs, keeping their expected results unchanged. Select a suite that matches the requirement and tests it thoroughly. No tools. Return only JSON {"cases":[four distinct candidate IDs]}.\n'
                prompts.append(prompt+'\n'.join(f'{j}. {json.dumps(c)}' for j,c in enumerate(opts,1)))
                job=len(prompts)
            records.append(dict(project=project,arm=arm,suite=i,job=job,options=opts))
(root/'blind.json').write_text(json.dumps(prompts,indent=2))
(root/'index.json').write_text(json.dumps(records,indent=2))
print(len(records),len(prompts))
