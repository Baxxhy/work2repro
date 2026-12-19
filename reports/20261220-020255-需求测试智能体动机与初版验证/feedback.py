import csv
def load(name):return list(csv.DictReader(open(name+'-12-20.csv')))
sig={x['key']:x for x in load('执行线索')}
assert len(sig)==291
base=load('直出全量')
w=csv.writer(open('反馈汇总-12-20.csv','w'),lineterminator='\n')
col=list(next(iter(sig.values())))[1:]
w.writerow(['group','n','multiple_attempts',*col[1:]])
for label in ['all','miss','sound','fp','control_only',*sorted({r['instance'].split('.')[0] for r in base})]:
 rows=[sig[r['instance']+'_'+r['spec']] for r in base if label in ['all',r['instance'].split('.')[0]] or r.get(label)=='1' or (label=='control_only' and all(r[k]=='0' for k in ('miss','sound','fp')))]
 w.writerow([label,len(rows),*[sum(int(r[c])>int(c=='attempts') for r in rows) for c in col]])
p=load('规划结果')
assert len(p)==16
for arm in ('review','formal'):
 for step in ('1','2'):
  rr=[r for r in p if r['arm']==arm and r['step']==step]
  print(arm,step,sum(int(r['complete']) for r in rr),sum(int(r['cases']) for r in rr),sum(r['rechecked']=='[]' for r in rr))
