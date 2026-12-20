from diagnose import *
old=next(P('..').glob('20261221-000046-*'))
hist=read(old/'历史核对-12-21.json')
sg={}
for row in csv.DictReader(next(P('..').glob('20261220-154728*/SG任务*.csv')).open()):
 if row['id'] in hist['SG']:
  sg[row['id']]={k:row[k] for k in ('group','mapping','hit')}
  sg[row['id']].update(n=0,fail={})
for r in csv.DictReader((old/'逐例-12-21.csv').open()):
 if r['task'] in sg and r['arm']=='Original':sg[r['task']]['n']+=1
for r in map(json.loads,open(old/'正确版异常链-12-21.jsonl')):
 sg[r['task']]['fail'][r['i']]=r['observation'][2] or r['observation'][0]
P('评测标签-12-21.json').write_text(json.dumps(dict(te=hist['TE'],sg=sg),ensure_ascii=False,indent=1)+'\n')
