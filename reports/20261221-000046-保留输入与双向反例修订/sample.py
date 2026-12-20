import hashlib,json,collections,ast,csv,re
from pathlib import Path as P
from agent import dump,sha
root=P('../..');T=root/'benchmarks/testexplora-local'
def rows(p):return list(csv.DictReader(next(P('..').glob(p)).open()))
def order(x):return sha('align-000046|'+x)
def data():
 t={v['task']:v for v in json.load(open(T/'lite517/merged.json'))}
 ex=set()
 for f in ('20261220-164250*/抽样清单*.csv','20261220-195800*/小样验证结果*.csv','20261220-154945*/批量双版本*.csv','20261220-154945*/筛选双版本*.csv','20261220-154945*/逐用例干预*.csv','20261220-172226*/样本*.csv','20261220-222347*/样本*.csv'):
  ex|={r['task'] for r in rows(f)}
 ex.update(json.load(open('../20261220-231451-双基准等规模可信测试选择/TE_suites.json')))
 used={t[k]['repo'] for k in ex if k in t}
 dump('排除清单-12-21.json',dict(tasks=sorted(k for k in ex if k in t),repos=sorted(used)))
 allrows=rows('20261220-154945*/逐任务*.csv')
 d={};strata=collections.defaultdict(list)
 for r in allrows:
  k=r['task'];v=t[k]
  if v['repo'] in used or int(r['n'])<3 or int(r['n'])>30 or any(r[f] not in ('0','False','') for f in ['err','skip','unknown_fn','no_docs']):continue
  g='Dirty' if int(r['fp']) and not int(r['clean']) else 'Flip' if int(r['fp']) else 'CleanNo' if int(r['clean']) else None
  if not g:continue
  a=T/'out'/k/'prompt.txt'
  if not a.is_file() or not (T/'archives'/f"{int(k.split('-')[0])}.tar.gz").exists():continue
  raw=a.read_text()
  if not ('## Test Entry Points' in raw and '## Documentation' in raw):continue
  text=raw.split('## Test Entry Points',1)[1].split('## Requirements for the generated unit tests')[0].strip()
  try:p=next(z for z in (T/v.get('logs','')/'test_generated.py',T/'out'/k/'test_generated.py',T/P(v.get('path','')).parent/'test_generated.py') if z.is_file() and hashlib.sha256(z.read_bytes()).hexdigest()==v['test_sha'])
  except StopIteration:continue
  code=p.read_text()
  if len(text)<130 or len(text)+len(code)>24000:continue
  m=ast.parse(code);nodes=list(v['score']['head'])
  fs={n.name:n.lineno for n in ast.walk(m) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test')}
  ns=[fs.get(s.split('[',1)[0].split('::')[-1],0) for s in nodes]
  if not all(ns) or ns!=sorted(ns) or len(nodes)!=int(r['n']):continue
  d[k]=dict(text=text,code=code,ids=nodes,repo=v['repo'],group=g)
  strata[g].append(k)
 print('excluded',len(used),'candidates',[(g,len(v),len({d[k]['repo'] for k in v})) for g,v in strata.items()])
 seen=set();result={}
 for g,n in [('Flip',3),('Dirty',7),('CleanNo',1)]:
  take=0
  for k in sorted(strata[g],key=order):
   if d[k]['repo'] in seen:continue
   seen.add(d[k]['repo']);result[k]=d[k];take+=1
   if take>=n or len(result)>=10:break
 print(collections.Counter(r['group'] for r in result.values()),len(result),sum(len(v['ids']) for v in result.values()))
 print([(k,v['repo'],v['group'],len(v['ids'])) for k,v in result.items()]);dump('.te',result)
if __name__=='__main__':data()
