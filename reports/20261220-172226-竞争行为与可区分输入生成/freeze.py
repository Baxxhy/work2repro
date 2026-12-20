from run_agent import *
import csv,sys,agent
def deny(*a,**kw):raise RuntimeError('uncached inference')
def records():
 data={};agent.sp.run=deny
 for r in map(json.loads,open('.inputs')):
  k=r['key'];d=Path('.work')/k
  if not all((d/(s+'.json')).is_file() for s in ['family',*stages]):continue
  rec=generate(r,d)
  rec['history']={};rec['over']={}
  for s in ['family',*stages]:
   obj=json.load(open(d/(s+'.json')))
   rec['history'][s]=[obj['key'],obj['history']]
   if (d/(s+'.exhausted')).exists():rec['over'][s]=json.load(open(d/(s+'.exhausted')))['history']
  data[k]=rec
 return data
if __name__=='__main__':
 replay='--replay' in sys.argv
 data=json.load(open('模型生成-12-20.json')) if replay else records()
 print('complete',len(data),flush=True)
 results={};packs={'SG':{},'TE':{}}
 import concurrent.futures as futures
 with futures.ProcessPoolExecutor(3) as workers:
  built=list(workers.map(materialize,data.values()))
 for (k,r),(code,trace) in zip(data.items(),built):
  assert re.fullmatch('[a-zA-Z0-9_-]+',k)
  writecodes(Path('.suites')/k,code)
  results[k]=trace
  packs['SG' if k.startswith('test_') else 'TE'][k]={a:code[a] for a in ('grid','free')}
  print(k,'alternatives',len(trace['masks']),'fallback',trace['fallback'],flush=True)
 if '--check' not in sys.argv:
  assert len(data)==31 and len(packs['SG'])==13
  if replay:assert results==json.load(open('反例与选例-12-20.json'))
  else:
   dump('模型生成-12-20.json',data);dump('反例与选例-12-20.json',results)
  for a,p in packs.items():dump(a+'_probes.json',p)
