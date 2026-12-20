from pathlib import Path
import json,hashlib,csv
old=Path('../20261220-164250-双基准全自动需求测试智能体')
prv=Path('../20261220-172226-竞争行为与可区分输入生成')
before={r['task'] for r in csv.DictReader(open(prv/'样本清单-12-20.csv'))}
docs=[r for r in map(json.loads,open(old/'.inputs')) if r['key'].startswith('test_')]
assert len(docs)==28 and len(before&set(r['key'] for r in docs))==13
with open('样本-12-20.csv','w') as f,open('.inputs','w') as g:
 w=csv.writer(f,lineterminator='\n');w.writerow(['task','previous_collision','siblings','prompt_hash'])
 for r in docs:
  k=r['key'];group=k.rsplit('_',1)[0]
  r['related']=sorted({s['text'] for s in docs if s['key'].rsplit('_',1)[0]==group and s['text']!=r['text']})
  s=json.dumps(r,ensure_ascii=False)
  w.writerow([k,int(k in before),len(r['related']),hashlib.sha256(s.encode()).hexdigest()])
  print(s,file=g)
