from pathlib import Path as P
from collections import Counter,defaultdict
import csv,json
D=P(__file__).resolve().parent
S=list(csv.DictReader((D/'逐规格-12-20.csv').open()))
L=[r for r in S if r['lite']]
assert len(L)==100 and len(S)==291
C={'同名异对象':[43,54,55,57],'链路绕过':[11,17,26,44,47,51],'其他对象或操作':[0,6,7,8,10,14,20,32,34,35,42,56,58,59]}
orig={a['id']:a for a in csv.DictReader(next(P('diagnostics').glob('20261214-103831*/逐题核验.csv')).open(encoding='utf-8-sig'))}
groups=defaultdict(list)
for r in L:
 a=orig[r['id']]
 assert (a['h_sound']=='True')==(r['lite']=='S')
 if r['hint']=='入口':
  label,=[k for k,ns in C.items() if int(a['n']) in ns]
  groups[label].append(r)
for label,g in groups.items():
 print(label,len(g),Counter(a['repo'] for a in g),Counter(a['diverge'] for a in g),Counter(a['leaf'] for a in g))
for title,g in [('全部',L),('入口',[r for r in L if r['hint']=='入口']),('全覆盖未达标',[r for r in S if r['hit']=='1.0' and r['result'] not in ('fp','sound')]),('同题双过',[r for r in L if r['lite'] in ('S','-','C') and r['result']!='fp'])]:
 print(title,len(g),Counter(a['repo'] for a in g))
 if g[0]['lite'] and title!='全覆盖未达标':
  for name,fn in [('可见',lambda a:a['visible']=='1'),('消歧',lambda a:a['disamb']=='S'),('全量直出',lambda a:a['result']=='sound')]:
   print(name,Counter((a['lite']=='S',fn(a)) for a in g))
  print('分歧',Counter(a['diverge'] for a in g),'入口叶名',Counter(a['leaf'] for a in g))
print('失配',Counter(r['repo'] for r in L if r['lite'] in ('S','-','C') and r['result']!='fp' and (r['lite']=='S')!=(r['result']=='sound')))
with (D/'入口复核-12-20.csv').open('w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['id','n','label','name_in_spec','note'])
 for k,g in groups.items():
  for r in g:w.writerow([r['id'],orig[r['id']]['n'],k,r['leaf'],r['note']])
X=json.load(open('benchmarks/testexplora-local/lite517/merged.json'))
Z=[];I=[]
for a in X:
 s=a.get('score',{});c=Counter();gg=defaultdict(Counter)
 for t,v in s.get('head',{}).items():
  z=s['base'][t][0]+v[0];c[z]+=1;gg[t.split('[',1)[0]][z]+=1
 h=a.get('head_counts',{}); clean=not(c['ff']+c['pf']+h.get('error',0)+h.get('errors',0))
 if not c:continue
 y,m=(set(map(tuple,s[k])) for k in ['hits','change'])
 Z.append((a['repo'],a['task'],clean,bool(c['fp']),bool(m) and m<=y,c))
 for t,v in gg.items():
  if v['fp']+v['pp']>=2:I.append((a['repo'],a['task'],a['pr'],t,v))
print('matrix',sum((z[-1] for z in Z),Counter()))
for title,g in [('全部',Z),('变更行全覆盖',[a for a in Z if a[4]])]:
 print(title,len(g),len(set(a[0] for a in g)),Counter(a[2:4] for a in g))
 for clean,det in [(True,False),(False,True),(True,True)]:
  c=Counter(a[0] for a in g if a[2:4]==(clean,det));print(clean,det,len(c),c.most_common(4))
for g in [I,[a for a in I if a[-1]['fp']],[a for a in I if a[-1]['fp'] and a[-1]['pp']]]:
 print('函数组',len(g),len(set(a[1] for a in g)),len(set((a[0],a[2]) for a in g)),len(set(a[0] for a in g)),sum((a[-1] for a in g),Counter()))
