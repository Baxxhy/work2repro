from pathlib import Path
import csv,json,hashlib
prev=Path('../20261220-164250-双基准全自动需求测试智能体')
collisions={r['task'] for r in csv.DictReader(open(prev/'可区分性诊断-12-20.csv')) if r['category']=='collision'}
meta={r['task']:r for r in csv.DictReader(open(prev/'抽样清单-12-20.csv')) if r['task'] in collisions}
assert len(collisions)==len(meta)==31 and sum(k.startswith('test_') for k in collisions)==13
old=json.load(open(prev/'生成记录-12-20.json'))
out=[]
with open('样本清单-12-20.csv','w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['task','repo','requirement_sha','seed_sha'])
 for r in map(json.loads,open(prev/'.inputs')):
  k=r['key']
  if k not in collisions:continue
  assert hashlib.sha256((r['text']+r['context']).encode()).hexdigest()==meta[k]['sha256']
  r['seed']=old[k]['source']
  w.writerow([k,r['repo'],meta[k]['sha256'],hashlib.sha256(r['seed'].encode()).hexdigest()])
  out.append(r)
assert len(out)==31
Path('.inputs').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in out))
print('domains',len(set(x['repo'] for x in out)))
