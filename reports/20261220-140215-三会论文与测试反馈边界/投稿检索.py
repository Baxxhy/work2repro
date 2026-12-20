import pyarrow.parquet as pq,collections,re,hashlib,sys
p=sys.argv[1]
r=pq.read_table(p,columns=['number','title','status','forum_url','id']).to_pylist()
print(hashlib.sha256(open(p,'rb').read()).hexdigest(),len(r),collections.Counter(a['status'] for a in r))
assert len(set(a['id'] for a in r))==len(r)
import csv
d={a['id']:a for a in r}
rows=list(csv.DictReader(open('三会逐篇证据-12-20.tsv'),delimiter='\t'))
assert len(rows)==21 and len({x['论文'] for x in rows})==21
print(collections.Counter(x['范围'] for x in rows))
for x in rows:
 if x['范围']!='ICLR投稿':continue
 n,k=x['核验依据'].split()
 assert str(d[k]['number'])==n and d[k]['status']=='Submission'
 print(n,k,d[k]['title'])
