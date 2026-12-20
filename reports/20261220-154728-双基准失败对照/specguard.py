import tarfile,json,csv,sys,collections,gzip,re,ast
from pathlib import Path as P
from collections import Counter
D=P(__file__).parent
def save(n,v):
 with (D/(n+'-12-20.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=v[0]);w.writeheader();w.writerows(v)
def read(t,n):return [json.loads(l) for l in t.extractfile(n)]
with tarfile.open(P(sys.argv[1])/'min.tgz') as t:
 ss=json.load(t.extractfile('eval_reports/summary.json'))
 ts=read(t,'eval_tasks.jsonl')
 ds=read(t,'differential/all_results.jsonl')
spec={a['instance_id']+'_'+b['spec']['spec_id']:b for a in ts for b in a['surviving_specs']}
s=[]
for i in ds:
 for sid,o in i['per_spec'].items():
  iid=i['instance_id'];uid='::'.join([iid,'local_codex_gpt-6-luna',sid]);k=iid+'_'+sid
  assert o['valid_cert'] is not None
  cr=uid in ss['negative_controls']['cross_spec_firing_certs']
  m=ss['mutant_lines']['per_spec'].get(uid,{}).get('mutant')
  f=o['gold_firing'];det=not o['missed'];snd=o['valid_cert'] and not cr
  assert o['valid_cert']==(det and not f)
  typ='正确版触发' if f else '漏检' if not det else '仅跨规格失分' if cr else 'Sound'
  z=spec[k]['spec'];fn=sorted(set(a.get('function') or '' for a in z.get('code_mapping',[])))
  s.append(dict(id=k,repo=iid.split('.')[0],group=typ,det=int(det),fp=int(f),cross=int(cr),sound=int(snd),gold_kind=o['gold_kind'],target_kind=o['mutant_kind'],hit=m,category=z['category'],mapping='|'.join(fn)))
if __name__=='__main__':
 print(Counter(a['group'] for a in s),Counter((a['fp'],a['det'],a['cross']) for a in s))
 for k in ['漏检','正确版触发','仅跨规格失分','Sound']:
  g=[a for a in s if a['group']==k]
  print(k,Counter('无' if a['hit']==None else '全' if a['hit']==1 else '零' if a['hit']==0 else '部分' for a in g),Counter(a['gold_kind'] for a in g),Counter(a['target_kind'] for a in g))
 print('项目',Counter(a['repo'] for a in s if not a['sound']))
 print('spec types',Counter(a['category'] for a in s))
 print('cross',[(a['id'],a['hit']) for a in s if a['group']=='仅跨规格失分'])
 save('SG任务',s)


raw={r['k']:r for r in json.load(gzip.open(P(sys.argv[1])/'raw.gz'))}
def bind(c):
 out=[]
 for n in ast.parse(c).body:
  if isinstance(n,(ast.Assign,ast.AnnAssign)) and any(isinstance(t,ast.Name) and t.id=='target' for t in getattr(n,'targets',[getattr(n,'target',None)])):out.append(ast.unparse(n.value))
  elif isinstance(n,ast.ImportFrom):out.extend((n.module or '')+'.'+i.name for i in n.names if i.asname=='target')
  elif isinstance(n,ast.FunctionDef) and n.name=='target':out.append('wrapper')
 return ','.join(out)

def outcome(v):
 return json.loads(v.rsplit('__FACTORY_ORACLE_DRIVER_RESULT__',1)[1].splitlines()[0])
for num,r in enumerate(s):
 a=raw[r['id']];b=bind(a['code']);assert a['o']['spec_id']==r['id'].split('_')[-1] and a['cross']==bool(r['cross'])
 assert a['t']['spec']==spec[r['id']]['spec']
 fns=set(n.split('.')[-1] for n in r['mapping'].split('|') if n)
 def mentioned(t):
  return any(re.search(r'(?<!\w)'+re.escape(n)+r'(?!\w)',t) for n in fns)
 g,h=map(outcome,[a['gold'],a['mutant']])
 assert g['kind']==r['gold_kind'] and h['kind']==r['target_kind']
 r.update(idx=num,target=b[:130],binding_name=int(mentioned(b)),in_test=int(mentioned(a['code'])),in_spec=int(mentioned(a['t']['spec']['text'])),gold_first=g['first_failure_index'],mutant_first=h['first_failure_index'],ran=h['cases_run'],truncated=int(h['cases_truncated_by_budget']))
if __name__=='__main__':
 save('SG任务',s)
 for t in ['漏检','Sound','正确版触发','仅跨规格失分']:
  v=[a for a in s if a['group']==t]
  print(t,Counter((a['in_test'],a['binding_name']) for a in v),sum(a['truncated'] for a in v),sum(a['in_spec'] for a in v))
 print('miss',Counter((a['in_test'],'none' if a['hit']==0 else 'unknown' if a['hit'] is None else 'hit') for a in s if a['group']=='漏检'))
 print('fp index',Counter((a['gold_first']==a['mutant_first'],a['gold_kind']==a['target_kind']) for a in s if a['fp']))

