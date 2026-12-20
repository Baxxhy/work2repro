from score import *
def parity(a,b,arms):
 m=load_any(a)
 seen=set();n=0;diff=[]
 for g,v,d in map(json.loads,open(b)):
  for k,z in d.items():
   assert (k,v) not in seen and k.startswith(g+'_')
   seen.add((k,v))
   assert set(arms)==set(z)
   for p,t in z.items():
    mode=next((x for x in ('same','matrix') if p.endswith('_'+x)),'diag')
    name=p if mode=='diag' else p[:-len(mode)-1]
    o=outcome(m[k][v][name],mode)
    n+=1
    if t!=(o=='pass'):diff.append((k,v,p,o,t))
 print(a,len(seen),n,'pytest mismatches',len(diff),diff[:5])
 assert len(seen)==258 and not diff
def load_any(f):
 s=collections.defaultdict(dict)
 for g,v,d in map(json.loads,open(f)):
  for k,x in d.items():
   assert v not in s[k];s[k][v]=x
 return s
def snapshots():
 s=load();t=load('SG观测摘要-12-20.jsonl');rows=[]
 for k,r in sorted(s.items()):
  n=k.rsplit('_',1)[1]
  for a in ARMS:
   for v,x in r.items():
    assert x[a]=={j:y for j,y in t[k][v][a].items() if j!='snapshot'}
   gold,repeat,neg=[t[k][v][a] for v in ['gold','repeat',n]]
   def usable(q):return q.get('observed')==['ok']*4 and None not in q.get('snapshot',[])
   go,no=outcome(gold,'diag'),outcome(neg,'diag')
   stage='unknown'
   if go!='pass':stage='bad_reference'
   elif not all(map(usable,[gold,repeat,neg])):stage='incomparable'
   elif gold!=repeat:stage='unstable'
   elif gold['snapshot']==neg['snapshot']:stage='equal'
   else:stage='different'
   rows.append(dict(task=k,arm=a,reference=go,target=no,stage=stage,miss=int(go==no=='pass')))
 write('观察分歧',rows)
 for a in ARMS:
  print(a,collections.Counter((x['stage'],x['miss']) for x in rows if x['arm']==a))
def audit_info():
 notes=json.load(open('独立审查-12-20.json'));w=json.load(open('见证检查-12-20.json'))
 res={}
 for k,v in notes.items():
  z=[b for i,b in w[k]['sample_zero_based_check']]
  assert len(z)==len(v['samples'])
  conflicts=z.count('rejects_allowed')+z.count('accepts_forbidden')
  res[k]=dict(task=k,binding=v['binding'],pairs=sum(i!=j and c!='?' for i,row in enumerate(v['pairs']) for j,c in enumerate(row)),samples=len(z),accepts_bad=z.count('accepts_forbidden'),rejects_good=z.count('rejects_allowed'),conflicts=conflicts,unknown=len(z)-conflicts-z.count('ok'))
 write('独立检查',list(res.values()))
 print('witness totals',[(m,sum(v[m] for v in res.values()),sum(v[m]>0 for v in res.values())) for m in list(next(iter(res.values())))[2:]])
 print('flagged',[k for k,v in res.items() if v['conflicts']])
 return notes,res
def review():
 notes,info=audit_info()
 first=load();second=load_any('SG补验-12-20.jsonl')
 assert set(first)==set(second)
 meta={r['task']:int(r['previous_collision']) for r in read('样本')}
 policies=['seed','partial','self','rule','note','checked']
 rows=[];diag=[];tables=[];pairs=[]
 for k,r in sorted(second.items()):
  g,n=k.rsplit('_',1)
  assert set(r)==set(first[k])
  row=dict(task=k,group=g,collision=meta[k],conflicts=info[k]['conflicts'],binding=info[k]['binding'])
  for a in policies:
   q={}
   for v,x in r.items():
    d=first[k][v]['solo_cross'] if a in ['seed','partial'] else x[a]
    z=outcome(d,'diag')
    if a=='partial' and z=='pass':
     cells=[(p,d['matrix'][i][j]) for i,line in enumerate(notes[k]['pairs']) for j,p in enumerate(line) if i!=j and p!='?']
     if any(c=='E' for p,c in cells):z='predicate'
     elif any(c!=p for p,c in cells):z='exchange'
    q[v]=z
   ok=q['gold']=='pass';kills=q[n] not in ('pass','import')
   spill=sorted(v for v in r if v not in ('gold',n) and q[v]!='pass')
   joint=ok and kills and not spill;strict=joint and q[n] in ('reject','exchange')
   label='correct_'+q['gold'] if not ok else 'miss' if not kills else 'spill' if spill else 'hit' if strict else 'hit_error'
   row[a]=label
   rows.append(dict(task=k,group=g,collision=meta[k],policy=a,good=int(ok),target=int(ok and kills),joint=int(joint),strict=int(strict),reason=label,gold=q['gold'],negative=q[n],spill='|'.join(spill)))
  diag.append(row)
 write('补验逐案例',diag);write('补验判定',rows)
 for split in ['all','collision','additional','conflict','no_conflict']+sorted(set(d['group'] for d in rows)):
  sub=[x for x in rows if split in ('all',x['group'],'collision' if x['collision'] else 'additional','conflict' if info[x['task']]['conflicts'] else 'no_conflict')]
  pol={p:{x['task']:x for x in sub if x['policy']==p} for p in policies}
  for a in policies:
   entries=list(pol[a].values())
   tables.append(dict(split=split,policy=a,n=len(entries),**{c:sum(x[c] for x in entries) for c in ['good','target','joint','strict']},spill=sum(x['reason']=='spill' for x in entries)))
  for a,b in [('partial','seed'),('self','seed'),('rule','self'),('note','self'),('checked','seed'),('checked','self'),('checked','rule'),('checked','note')]:
   for c in ['good','joint','strict']:
    diff=lambda p,q:sorted(k for k,v in pol[p].items() if v[c]>pol[q][k][c])
    w,l=diff(a,b),diff(b,a)
    pairs.append(dict(split=split,method=a,reference=b,metric=c,w=len(w),l=len(l),p=exact(len(w),len(l)),wins='|'.join(w),losses='|'.join(l)))
 write('补验统计',tables);write('补验配对',pairs)
 for x in tables[:6]:print(*x.values())
def usage():
 for f in ['推理记录','补验推理']:
  entries=json.load(open(f+'-12-20.json'))
  for a in next(iter(entries.values())):
   h=[item for r in entries.values() for item in r[a][1] if len(item)==4]
   print(a,len(h),sum(int(i[2].replace(',','') or 0) for i in h))
if __name__=='__main__':
 parity('SG执行-12-20.jsonl','SG独立复验-12-20.jsonl',[x['policy'] for x in read('组别统计')[:8]])
 snapshots()
 if __import__('sys').argv[1:]:audit_info()
 else:
  parity('SG补验-12-20.jsonl','SG补验复核-12-20.jsonl',['self','rule','note','checked'])
  review();usage()
