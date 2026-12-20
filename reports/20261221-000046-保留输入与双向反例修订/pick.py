from sample import *
sg=json.load(open('.sg'))
records=rows('20261220-154728*/SG任务*.csv')
d=json.load(open('.te'))
for repo in ['Netflix__metaflow','mwaskom__seaborn']:
 for category,n in [('Sound',1),('漏检',1 if repo.startswith('Netflix') else 3),('正确版触发',2 if repo.startswith('Netflix') else 1)]:
  ids=sorted([r['id'] for r in records if r['repo']==repo and r['group']==category and r['id'] in sg],key=order)
  for k in ids[:n]:
   d[k]=dict(repo=repo,group=category,**sg[k])
print(len(d))
for k,r in d.items():
 print(k,r['group'],len(r['code']),r['repo'],r.get('entry',''))
dump('样本-12-21.json',{k:{q:r[q] for q in ['repo','group']} for k,r in d.items()})
dump('inputs.json',{k:{q:v for q,v in r.items() if q!='group'} for k,r in d.items()})
