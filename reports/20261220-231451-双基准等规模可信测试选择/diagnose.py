from choose import *
from evaluate import write,score,load_te
from repo_index import sign
from protocol import te
def prefer(idx,src):
 entries=re.findall(r'^ *(?:async )?def +\w+\(.*?\).*?:\s*$',src.split('## Documentation')[0],re.M)
 names=[]
 for v in entries:
  try:f=ast.parse(v.strip()+'\n    pass').body[0];s=sign(f)
  except Exception:continue
  if f.name in idx['functions'] and idx['functions'][f.name]:
   idx['functions'][f.name]=s;names.append(f.name)
  elif s['pos'] and s['pos'][0] in ('self','cls'):
   match=[v for v in idx['classes'].values() if v and f.name in v['methods']]
   if len(match)==1:
    s['decor']=['classmethod'] if s['pos'][0]=='cls' else []
    match[0]['methods'][f.name]=s;names.append(f.name)
 return names
def main():
 db=load_te();d=read('.te');idx=read('TE签名-12-20.json');rows=[]
 for k,(r,y) in db.items():
  cards=r['cards'];replaced=prefer(idx[k],d[k]['text']);changes=[]
  for i,(c,n) in enumerate(zip(cards,r['ids'])):
   q=te(d[k],n,idx[k]);valid=all(v[1] in ('ok','?') for v in q)
   if valid!=c['valid']:changes.append(str(i+1))
   c['valid']=valid
  for num in [1,3]:
   ids=choose(cards,num,'Formal');ok,h,j=score(y,ids)
   rows.append(dict(task=k,k=num,updated=' '.join(replaced),changed=' '.join(changes),chosen=' '.join(map(str,ids)),correct=ok,hit=h,joint=j))
 write('公开签名优先诊断',rows)
 for n in [1,3]:
  s=[v for v in rows if v['k']==n]
  print(n,[(v['task'],v['changed']) for v in s if v['changed']],{q:sum(v[q] for v in s) for q in ['correct','hit','joint']})
def demos():
 q=read('.examples')
 for k,v in q.items():v['signature']=''
 generate(q,'示例')
 for k,d in read('示例决策-12-20.json').items():
  print(k,'risk,coverage',[(x['risk'],len(x['cover'])) for x in d['cards']],d['selected']['1'],d['selected']['3']['Formal'])
if __name__=='__main__':main();demos()
