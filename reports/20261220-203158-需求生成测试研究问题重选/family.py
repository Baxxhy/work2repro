import collections,csv,sys
from pathlib import Path
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../20261220-154728-双基准失败对照')
t={r['id']:r for r in csv.DictReader(open(root/'TE任务-12-20.csv'))}
v={(r['id'],r['index']):r['direction'] for r in csv.DictReader(open(root/'TE用例-12-20.csv'))}
d=collections.defaultdict(list)
for x in csv.DictReader(open('函数分组-12-20.csv')):
 k=x['task'];d[k].append((int(x['group']),int(x['line']),v[k,x['index']]))
assert len(v)==sum(map(len,d.values()))==6720 and len(d)==507
table=[]
for k,z in d.items():
 groups=collections.defaultdict(list)
 for g,l,f in z:groups[g].append(f)
 lines=[l for g,l,f in z]
 row=dict(task=k,repo=t[k]['repo'],ordered=int(all(lines) and lines==sorted(lines)),groups=len(groups),cases=len(z))
 for name,s in [('full',z),('p5',z[:5]),('s5',z[-5:]),('func5',[x for x in z if x[0]<=5]),('round5',sorted(enumerate(z),key=lambda p:(sum(x[0]==p[1][0] for x in z[:p[0]]),p[0]))[:5])]:
  if name=='round5':s=[x for i,x in s]
  a={x[2] for x in s}
  row[name+'_n']=len(s);row[name+'_flip']=int('fp' in a);row[name+'_clean']=int(not a&{'ff','pf'} and not int(t[k]['errors']))
  row[name+'_joint']=row[name+'_flip']*row[name+'_clean']
 if row['full_flip'] and not row['full_clean']:
  row['mixed']=int(any('fp' in a and set(a)&{'ff','pf'} for a in groups.values()))
  row['whole_function_possible']=int(any('fp' in a and not set(a)&{'ff','pf'} for a in groups.values()))
 else:row['mixed']=row['whole_function_possible']=''
 table.append(row)
with open('按函数对照-12-20.csv','w') as f:
 w=csv.DictWriter(f,list(table[0]),lineterminator='\n');w.writeheader();w.writerows(table)
print('dirty and parameterized grouping',collections.Counter((x['mixed'],x['whole_function_possible']) for x in table if x['mixed']!=''))
for sub in [table,[r for r in table if r['ordered']]]:
 print('sample',len(sub))
 for p in ['full','p5','s5','func5','round5']:
  print(p,*[sum(r[p+'_'+m] for r in sub) for m in ('n','flip','clean','joint')],len({(r['repo'],t[r['task']]['pr']) for r in sub if r[p+'_flip']}))
print('PR-level aggregation needs the original scoring rule. Last column is distinct PRs with at least one retained flip.')
print('only mixed examples',[(r['task'],r['repo']) for r in table if r['whole_function_possible']==0][:5])
