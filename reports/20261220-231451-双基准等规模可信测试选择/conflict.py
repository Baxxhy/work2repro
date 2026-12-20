from diagnose import *
def main():
 db=load_te();d=read('.te');idx=read('TE签名-12-20.json');rows=[]
 for k,(r,y) in db.items():
  src=d[k]['text'];cards=r['cards'];changes=[]
  for section in src.split('Function/Method:')[1:]:
   name=section.splitlines()[0].strip().split(':')[-1].strip()
   if not idx[k]['functions'].get(name):continue
   args=re.findall(r'(?ms)^\s*(?:Args|Parameters|Arguments):[^\S\n]*\n(.*?)(?=\n\S|\Z)',section)
   new=set(a for blk in args for a in re.findall(r'(?m)^\s*([A-Za-z_]\w*)\s*(?:\([^\n]+?\))?\s*:',blk))
   sig=idx[k]['functions'][name];extra=new-set(sig['kw'])-set(sig['pos'])
   if extra:sig['kw']+=sorted(extra)
  for i,(c,n) in enumerate(zip(cards,r['ids'])):
   q=te(d[k],n,idx[k]);valid=all(v[1] in ('ok','?') for v in q)
   if valid!=c['valid']:changes.append(str(i+1))
   c['valid']=valid
  for num in [1,3]:
   ids=choose(cards,num,'Formal');ok,h,j=score(y,ids)
   rows.append(dict(task=k,k=num,changed=' '.join(changes),chosen=' '.join(map(str,ids)),correct=ok,hit=h,joint=j))
 write('正文冲突诊断',rows)
 for n in [1,3]:
  s=[v for v in rows if v['k']==n]
  print(n,[(v['task'],v['changed']) for v in s if v['changed']],{q:sum(v[q] for v in s) for q in ['correct','hit','joint']})
if __name__=='__main__':main()
