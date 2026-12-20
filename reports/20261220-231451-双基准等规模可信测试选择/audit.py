"""Offline verification of the published selection and scores."""
from evaluate import *
from choose import choose,atoms
def get(n):return list(csv.DictReader(open(n+'-12-20.csv')))
def audit():
 tasks={}
 for f in sorted(P('.').glob('*决策-12-20.json')):
  if f.name.startswith('示例'):continue
  prefix=f.name.split('决策')[0];d=read(f);labels=read(prefix+'标注-12-20.json')
  v=read('TE_suites.json' if prefix=='TE' else prefix+'.json')
  assert set(v)==set(d)==set(labels)
  for k,r in d.items():
   assert r['ids']==v[k]['ids']
   def sha(q):return hashlib.sha256(q.encode()).hexdigest()
   assert sha(v[k]['code'])==r['code_hash'] and sha(v[k]['text'])==r['text_hash']
   assert all(q in v[k]['text'] and 6<=len(q)<=140 for q in r['clauses'].values())
   assert all(c['risk']==sum({1:0,2:1,3:3}[m] for m in c['grades'].values()) and set(c['cover'])<=set(r['clauses'].values()) for c in r['cards'])
   for s in (1,3):
    choices=r['selected'][str(s)]
    for a in ['Formal','NoRisk','NoCover','NoProtocol']:
     assert choose(r['cards'],s,a)==choices[a]
    for a in ('Review','First','Formal'):
     ids=choices[a]
     assert v[k]['sets'][a+str(s)]==ids
     assert len(ids)==len(set(ids)) and all(1<=i<=len(r['ids']) for i in ids)
     if not ids:assert a=='Formal' and sum(c['valid'] for c in r['cards'])<s
     else:assert len(ids)==s
   tasks[k]=prefix
  print('verified',prefix,'tasks',len(d),'cases',sum(len(v['ids']) for v in d.values()),'quoted',sum(len(v['clauses']) for v in d.values()))
 for f in list(P('.').glob('SG_*冻结*.txt'))+[P('TE冻结-12-20.txt')]:
  for line in f.read_text().splitlines():
   if line.startswith('#'):continue
   digest,path=line.split('  ')
   assert hashlib.sha256(P(path).read_bytes()).hexdigest()==digest,path
 assert len(tasks)==50
 assert len(set(x['repo'] for x in read('TE决策-12-20.json').values()))==30
 assert not set(read('排除清单-12-20.json')['repos'])&set(x['repo'] for x in read('TE决策-12-20.json').values())
 for p in P('.').glob('*.py'):compile(p.read_text(),p.name,'exec')
 for data in ['TE','SG']:
  tt=collections.defaultdict(list)
  for r in get('分层明细'):
   if data==r['data']:tt[r['task']].append(r)
  for y in ('correct','hit'):
   groups=[]
   for g in tt.values():
    vals=[(int(x['risk'])<int(z['risk']))+.5*(int(x['risk'])==int(z['risk'])) for x in g for z in g if x[y]=='1' and z[y]=='0']
    if vals:groups.append(statistics.mean(vals))
   print(data,y,'within-task comparison n, AUC',len(groups),round(statistics.mean(groups),4) if groups else '-')
  for k in ('1','3'):
   r=[v for v in get('任务配对') if v['data']==data and v['k']==k]
   for m in ['Formal','First','Review']:
    print(data,k,m,'net new vs all, loss vs all',sum(v[m]=='1' and v['All']=='0' for v in r),sum(v[m]=='0' and v['All']=='1' for v in r))
  print(data,'same-size-only k3',[(m,sum(int(v[m]) for v in get('任务配对') if v['data']==data and v['k']=='3' and v['selected'])) for m in ('Formal','First','Review')])
 print('PASS')
if __name__=='__main__':audit()
