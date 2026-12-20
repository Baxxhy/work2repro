from score import *
r=load();records={}
for k,v,x,h in map(json.loads,open('SG位置复核-12-20.jsonl')):
 assert r[k][v]==x and (k,v) not in records
 records[k,v]=h
assert len(records)==56
out=[]
for row in read('观察分歧'):
 k=row['task'];a=row['arm'];n=k.rsplit('_',1)[1]
 g=records[k,'gold'][a];t=records[k,n][a];hit=max(g+t+[0])
 out.append(dict(row,gold_trace=''.join(map(str,g)),target_trace=''.join(map(str,t)),reach=hit))
write('位置与分歧',out)
for a in ARMS:
 print(a,collections.Counter((row['stage'],row['reach']) for row in out if row['arm']==a))
print('Trace matched',len(records),'states')
