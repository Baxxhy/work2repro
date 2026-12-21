from aggregate import *
def writecsv(name,rows):
 with open(name+'-12-21.csv','w',newline='') as file:
  w=csv.DictWriter(file,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
  w.writeheader();w.writerows(rows)
def csvrows(path):
 return {x['id']:x for x in csv.DictReader(path.open(encoding='utf-8-sig'))}
if not P('.cache.json').exists():
 with cf.ThreadPoolExecutor(10) as pool:save(P('.cache.json'),list(pool.map(key,q)))
r=read(P('.cache.json'))
past=csvrows(next(P('..').glob('20261220-154728-*/TE任务-12-20.csv')))
shist=csvrows(next(P('..').glob('20261214-103831-*/逐题核验.csv')))
def precheck(k):
 a=read(L/'.work'/k/'base0.json')
 if a['rc'] not in (0,1) or a['collection'] or not a['items'] or any(t[0]=='error' for t in a['items'].values()):return 'setup'
 return 'possible' if any(t[0]=='fail' for t in a['items'].values()) else 'no_base_failure'
def classify(x):
 k=x['id'];sg=x['ds']=='SG'
 if sg:
  x['old_strict']=int(shist[k]['h_sound']=='True')
 else:
  h=past[k]
  if int(h['n']):
   x['old_clean']=int(not any(int(h[n]) for n in ('ff','pf','errors')))
   x['old_hit']=int(int(h['fp'])>0)
   x['old_strict']=x['old_clean']*x['old_hit']
   x['old_n']=int(h['n'])
 if x['source']=='missing':
  x['reason']='dependency_mount' if k=='1090-002' else 'base_setup';return
 x['certified']=int(x['plus']+x['minus']>0)
 if not x['changed']:
  x['before']=x['strict'];x['basis']='unchanged'
 elif sg:
  e=read(out/(k+'.draft.json'))
  assert all(a and a[0][0] not in ('build_error','runtime_error') for a in e.values())
  t=k.rsplit('_',1)[1]
  x['before']=int(all(y[0]=='pass' for v,a in e.items() if v!=t for y in a) and any(y[0]=='reject' for y in e[t]));x['basis']='replayed'
  x['draft_cases']=len(e['gold'])
 else:
  reason=precheck(k)
  if reason!='possible':x['basis']=reason;x['before']=0
  elif (out/(k+'.draft.json')).exists():
   e=read(out/(k+'.draft.json'))
   h=e['head']['final'];b=read(L/'.work'/k/'base0.json')
   assert any(z[0]=='fail' for z in b['items'].values())
   x['basis']='head_replayed' if h['rc'] in (0,1) and not h['collection'] and h['items'].keys()==b['items'].keys() else 'head_invalid'
   x['before']=int(x['basis']=='head_replayed' and all(t[0]=='pass' for t in h['items'].values()))
   x['draft_cases']=len(b['items'])
   x['draft_head_bad']=sum(t[0]!='pass' for t in h['items'].values())
   x['draft_f2p']=sum(v[0]=='fail' and h['items'].get(n,['?'])[0]=='pass' for n,v in b['items'].items())
  else:x['basis']='pending';return
 x['delta']=x['strict']-x['before']
with cf.ThreadPoolExecutor(8) as p:list(p.map(classify,r))
writecsv('逐题效果',r)
def sums(a,cols):
 return {k:sum(x.get(k,0) for x in a) for k in cols.split()}
repos=[]
for ds in ['SG','TE']:
 z=[x for x in r if x['ds']==ds]
 a=[x for x in z if 'strict' in x]
 b=[x for x in a if 'old_strict' in x]
 print(ds,len(a),len(set(x['repo'] for x in a)),len(z),'old',sums(z,'old_n old_strict old_clean old_hit'))
 print(sums(a,'cases clean hit strict sound specific anyfail f2p ff pf skips certified plus minus matched alerts refine setup changed quarantine rollback'))
 print('matched tasks',sum(bool(x['matched']) for x in a),'alert tasks',sum(bool(x['alerts']) for x in a),'clean+hit repos',len(set(x['repo'] for x in a if x['strict'])))
 print('vs history',len(b),sums(b,'old_strict strict old_clean clean old_hit hit old_n cases'),collections.Counter((x['old_strict'],x['strict']) for x in b))
 print('draft',collections.Counter(x['basis'] for x in a),collections.Counter((x.get('before'),x['strict']) for x in a))
 for x in a:
  if x.get('delta'):print('delta',x['id'],x['repo'],x['delta'],x['basis'],x['refine'],x['quarantine'],x.get('draft_f2p'),x.get('draft_head_bad'))
 print('missing',[x['id'] for x in z if x['source']=='missing'])
 print('strict top',collections.Counter(x['repo'] for x in a if x['strict']).most_common(6))
 for repo in sorted(set(x['repo'] for x in z)):
  sub=[x for x in z if x['repo']==repo]
  repos.append(dict(ds=ds,repo=repo,n=len(sub),scored=sum('strict' in x for x in sub),**sums(sub,'clean hit strict before delta matched alerts')))
writecsv('逐项目效果',repos)

