from sample import *
pairs=collections.defaultdict(list)
for r in rows('20261220-154728*/TE用例*.csv'):pairs[r['id']].append(r['direction'])
old=rows('20261220-154728*/TE任务*.csv')
t=[r for r in old if r['id'] in pairs]
flips=[r for r in t if int(r['fp'])]
dirty=[r for r in flips if int(r['ff'])+int(r['pf'])+int(r['errors'])]
print('paired repos flips dirty no_pf only_one_bad',len(t),len(set(r['repo'] for r in t)),len(flips),len(dirty),sum(int(r['pf'])==0 for r in dirty),sum(int(r['pf'])+int(r['ff'])==1 and int(r['errors'])==0 for r in dirty))
y=read=json.load(open('TE决策-12-20.json'))
tags={}
for v in json.load(open(T/'lite517/merged.json')):
 k=v['task']
 if k in y:
  assert list(v['score']['head'])==list(v['score']['base'])==y[k]['ids']
  assert [v['score']['base'][i][0]+v['score']['head'][i][0] for i in y[k]['ids']]==pairs[k]
  tags[k]=pairs[k]
dump('TE历史-12-20.json',tags)
