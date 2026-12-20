from prepare import *
import csv
def rows(p):return list(csv.DictReader(next(P('..').glob(p)).open()))
te={k:[] for k in db if '__' not in k};sg={}
for row in rows('20261220-154728*/TE用例*.csv'):
 if row['id'] in te:
  te[row['id']].append([row[q] for q in ('direction','head')])
for row in rows('20261220-154728*/SG任务*.csv'):
 if row['id'] in db:sg[row['id']]=[int(row[q]) for q in ('sound','det','fp','cross')]
assert all(len(db[k]['ids'])==len(v) for k,v in te.items()) and len(sg)==9
dump('历史核对-12-21.json',dict(TE=te,SG=sg))
