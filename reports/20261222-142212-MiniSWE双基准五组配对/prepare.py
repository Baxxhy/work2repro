"""Reconstruct task inputs from locally licensed datasets, with no score inputs."""
import os,hashlib,json
from plan import read,Path
tasks=read('entries.json')
lock=read('清单-12-22.json')
data=read('.te/data.json')
for k,v in tasks.items():
    if v['benchmark']=='TE':
        docs=json.loads(data[int(k.split('-')[0])]['documentation'])
        v['text']='\n\n'.join(t+'\n'+docs[t] for t in v['entries'] if t in docs)
for line in Path(os.environ['W'],'benchmarks/SpecGuardBench/data/full_set.jsonl').read_text().splitlines():
    r=json.loads(line)
    k=r['instance_id']+'_'+r['spec']['spec_id']
    if k in tasks:tasks[k]['text']=r['spec']['text']
assert len(tasks)==40 and all(hashlib.sha256(t['text'].encode()).hexdigest()==lock[k]['requirement'] for k,t in tasks.items())
def put(name,obj):
    f=Path('.cache',name+'.json')
    if f.exists():assert read(f)==obj
    else:f.write_text(json.dumps(obj))
put('input',tasks)
if not Path('.cache/original.json').exists():put('original',{k:dict(commit=v['commit']) for k,v in lock.items()})
put('exclude',read('exclusions.json'))
