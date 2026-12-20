from test_explora import *
import sys
w=P(sys.argv[1])
g=[]
for r in x:
 k=r['task'];d=w/'ab'/k
 if not d.exists():continue
 old=r['score'];new=json.load(open(d/'score.json'))
 assert new['head'].keys()==old['head'].keys()
 idx={}
 for s in ['base','head']:
  tr=[t for h,t in parse(log(r,s))]
  after=[t for h,t in parse((d/(s+'.log')).read_text())]
  e1=[a for a,v in old[s].items() if v=='fail']
  e2=[a for a,v in new[s].items() if v=='fail']
  assert len(tr)==len(e1) and len(after)==len(e2)
  for key,b in zip(e1,tr):
   if signature(b)!='旧inspect接口':continue
   a=after[e2.index(key)] if key in e2 else ''
   typ='通过' if not a else 'ValidationFailure与False' if 'ValidationFailure' in a and 'False' in a else signature(a)
   if a and typ!='ValidationFailure与False':print('other',k,s,a[:140])
   g.append(dict(id=k,side=s,idx=list(old[s]).index(key)+1,after=typ))
 print(k,[(z,sum(v=='pass' and o['base'][c]=='fail' for c,v in o['head'].items())) for z,o in [('old',old),('new',new)]])
save('版本对照',g)
print(Counter((r['side'],r['after']) for r in g))
