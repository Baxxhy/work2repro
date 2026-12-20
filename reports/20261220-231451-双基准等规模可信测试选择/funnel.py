"""Post-hoc exact decomposition for k=3. Never supplies observations to the selector."""
from evaluate import *
def main():
 rows=[]
 for b,db in [('TE',load_te()),('SG',load_sg())]:
  for key,(r,y) in db.items():
   cards=r['cards']; pool=[]
   for ids in itertools.combinations(range(1,len(y)+1),3):
    v=[cards[i-1] for i in ids]
    pool.append((ids,score(y,ids)[2],all(c['valid'] for c in v),len(set().union(*(set(c['cover']) for c in v))),sum(c['risk'] for c in v)))
   row=dict(data=b,task=key)
   def update(label):
    row[label+'_sets']=len(pool);row[label+'_success']=sum(p[1] for p in pool)
    row[label+'_possible']=int(any(p[1] for p in pool))
    row[label+'_expected']=row[label+'_success']/max(1,len(pool))
   update('input')
   pool=[p for p in pool if p[2]];update('protocol')
   n=max((p[3] for p in pool),default=0)
   pool=[p for p in pool if p[3]==n];update('cover')
   n=min((p[4] for p in pool),default=0)
   pool=[p for p in pool if p[4]==n];update('risk')
   pool=pool[:1];update('order')
   assert (list(pool[0][0]) if pool else [])==r['selected']['3']['Formal']
   rows.append(row)
  for label in ['input','protocol','cover','risk','order']:
   s=[v for v in rows if v['data']==b]
   print(b,label,'possible',sum(v[label+'_possible'] for v in s),'uniform expected',round(sum(v[label+'_expected'] for v in s),3))
 write('逐级淘汰',rows)
if __name__=='__main__':main()
