from freeze import build
from align import *
from score import save
import hashlib,collections
def check_sums():
 for f in P('.').glob('*冻结-12-21.txt'):
  for l in f.read_text().splitlines():
   if l.startswith('#'):continue
   digest,p=l.split('  ')
   assert hashlib.sha256(P(p).read_bytes()).hexdigest()==digest,p
def checkmain(sets):
 check_sums();stats=[];witness=[];loc=[];calls=[];fail=[];explore=[]
 hist=load('历史核对-12-21.json')
 for ds in sets:
  pool=load(ds+'-suites.json');logs=load(ds+'-calls.json')
  assert build(ds,logs)[0]==pool
  if ds=='Extra':assert all(len(set(p['variants'].values()))==1 for p in pool.values())
  info=collections.Counter()
  for k,x in logs.items():
   r=db[k];audit=x['hidden' if ds=='Extra' else 'audit']['answer']
   al=x['hidden_alignment' if ds=='Extra' else 'alignment']
   q=solveall(k,r,audit)
   assert q['parse']==al['parse']
   def simp(d):return [(c.get('line'),c.get('over'),c.get('under'),bool(c.get('error'))) for c in d['checks']]
   assert simp(q)==simp(al)
   rows=al['checks'];models=parse(audit)['models'] if al['parse'] else []
   if al['parse']:
    for num in parse(audit).get('explore',[]):explore.append((ds,k,num))
   for st,v in x.items():
    if 'tokens' in v:calls.append(dict(data=ds,task=k,stage=st,rc=v['rc'],seconds=v['seconds'],tokens=v['tokens']))
   valid=[c for c in rows if c.get('over') in ('sat','unsat') and c.get('under') in ('sat','unsat')]
   for c in rows:
    if c.get('error'):info[c['error']]+=1
   for m,c in zip(models,rows):
    loc.append(dict(data=ds,task=k,line=c.get('line'),phi=c.get('phi'),req=c.get('req'),quote=m.get('quote'),over=c.get('over'),under=c.get('under'),error=c.get('error')))
   for w in al['feedback']:witness.append(dict(data=ds,task=k,**w))
   stats.append(dict(data=ds,task=k,lines=len(atoms(r['code'])),submitted=len(rows),valid=len(valid),unique_valid=len({c['line'] for c in valid}),over=sum(c['over']=='sat' for c in valid),under=sum(c['under']=='sat' for c in valid),explore=len(parse(audit).get('explore',[])) if al['parse'] else 0))
   if ds=='TE':
    fs={n.name:n for n in ast.walk(ast.parse(r['code'])) if isinstance(n,ast.FunctionDef)}
    for i,(node,(seq,kind)) in enumerate(zip(r['ids'],hist[ds][k]),1):
     if seq[-1]!='f':continue
     fn=fs[node.split('[')[0].split('::')[-1]]
     inside=lambda n:fn.lineno<=n<=fn.end_lineno
     fail.append(dict(task=k,idx=i,kind=kind,node=node,ast_lines=sum(inside(l) for l in atoms(r['code'])),proposed=sum(inside(c['line']) for c in rows),modeled=sum(inside(c['line']) for c in valid),feedback=sum(inside(w['line']) for w in al['feedback'])))
  print(ds,'failure reasons',dict(info))
  group=[v for v in stats if v['data']==ds]
  print(ds,'tasks',len(group),'with modeled checks',sum(v['valid']>0 for v in group),'with witnesses',sum(v['over']+v['under']>0 for v in group),{n:sum(v[n] for v in group) for n in list(group[0])[2:]})
  for st in sorted(set(v['stage'] for v in calls if v['data']==ds)):
   vals=[v for v in calls if v['data']==ds and v['stage']==st]
   print(st,'calls/errors/tokens',len(vals),sum(v['rc']!=0 for v in vals),sum(v['tokens'] or 0 for v in vals))
 print('explore',explore)
 print('TE failing historical cases',len(fail),'proposed/in modeled functions',sum(v['proposed']>0 for v in fail),sum(v['modeled']>0 for v in fail),collections.Counter(v['kind'] for v in fail))
 for name,v in [('建模统计',stats),('公式审计',loc),('模型调用',calls),('失败所在函数',fail)]:save(name,v)
 dump('反例记录-12-21.json',witness)
 print('verified')
if __name__=='__main__':checkmain(sys.argv[1:] or ['TE','SG','Extra'])
