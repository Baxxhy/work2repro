"""Historical full minus Lite. Read paired outcomes only. Ignore fixtures and unpaired rows."""
from pathlib import Path as P
import json,hashlib,csv
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
D=P(__file__).resolve().parent
T=P('benchmarks/testexplora-local')
orig=next(P('diagnostics').glob('20261220-055712*/任务核验*.csv'))
print('input',hashlib.sha256(orig.read_bytes()).hexdigest())
base,retry=[json.load((T/'fix4/live'/p).open())['tasks'] for p in ['outcomes.json','all-retries.json']]
main={a['task']:a['repo'] for a in csv.DictReader((D/'逐任务-12-20.csv').open())}
seen=set(main.values())
rows=list(csv.DictReader(orig.open()))
assert len(rows)==2389 and set(main)<={r['task'] for r in rows}
def read(r):
 k=r['task'];repo=r['project'];st=r['status']
 out=[k,repo,int(repo not in seen),r['pr_index'],st]
 if st not in ('baseline','retry1','retry2'):return out+['']*7
 path=T/(retry[k]['later_retry'] if st=='retry2' else (base if st=='baseline' else retry)[k])['score']
 raw=path.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==r['score_sha256']
 s=json.loads(raw)
 if s['head'].keys()!=s['base'].keys():return out[:4]+['partial_names']+['']*7
 groups=defaultdict(Counter);c=Counter()
 for t,v in s['head'].items():
  z=s['base'][t][0]+v[0];c[z]+=1;groups[t.split('[',1)[0]][z]+=1
 assert c['fp']==int(r['fail_to_pass']) and c['fp']+c['pp']==int(r['passed']) and sum(c.values())==int(r['matched']),k
 multi=[v for v in groups.values() if v['pp']+v['fp']>=2]
 return out+[c[z] for z in ('pp','fp','ff','pf')]+[len(multi),sum(bool(v['fp']) for v in multi),sum(bool(v['fp'] and v['pp']) for v in multi)]
with ThreadPoolExecutor(10) as ex:
 z=list(ex.map(read,[r for r in rows if r['task'] not in main]))
with (D/'精简集外任务-12-20.csv').open('w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['task','repo','new_repo','pr_index','status','pp','fp','ff','pf','multi','with_f2p','mixed']);w.writerows(z)
for title,subset in [('扩展',z),('无仓库交集',[a for a in z if a[2]])]:
 g=[a for a in subset if a[5]!='']
 print(title,len(subset),len(set(a[1] for a in subset)),Counter(a[4] for a in subset),len(g),len(set(a[1] for a in g)))
 print('总计',*[sum(a[i] for a in g) for i in range(5,12)])
 for cond in [lambda a:a[6],lambda a:a[6] and a[7]+a[8],lambda a:a[11],lambda a:a[10]]:
  c=Counter(a[1] for a in g if cond(a));print(sum(c.values()),len(c),c.most_common(4))
