from evaluate import *
def main():
 td=load_te()
 sd=load_sg()
 sgmeta=list(csv.DictReader(P('SG历史-12-20.csv').open()))
 old={r['id']:r for r in sgmeta}
 compare=[]
 for k,(r,y) in sd.items():
  good,h,j=score(y,range(1,len(y)+1))
  compare.append(dict(task=k,original_sound=old[k]['sound'],original_detect=old[k]['det'],original_fail_correct=old[k]['fp'],replay_correct=good,replay_hit=h,replay_strict=j))
 write('SG原始口径核对',compare)
 print('SG historical Sound / strict / disagreements',sum(int(d['original_sound']) for d in compare),sum(d['replay_strict'] for d in compare),sum(int(d['original_sound'])!=d['replay_strict'] for d in compare))
 stats=[];call=[];match=[]
 for b,g in [('TE',td),('SG',sd)]:
  for k,(r,y) in g.items():
   n=len(y)
   ok,h,j=score(y,range(1,n+1))
   bad=sum(not v[0] for v in y)
   stats.append(dict(data=b,repo=r['repo'],task=k,cases=n,all_pass=ok,hit=h,joint=j,failed=bad,usable_hits=sum(int(a and h1 and c) for a,h1,c in y),can_deliver3=int(sum(a and c for a,_,c in y)>=3 and any(a and h1 and c for a,h1,c in y)),first3=score(y,[1,2,3])[2],self3=score(y,r['selected']['3']['Review'])[2],formal3=score(y,r['selected']['3']['Formal'])[2]))
   for j,c in enumerate(r['cards']):
    gr=list(map(int,c['grades']))
    match.append(dict(data=b,task=k,case=j+1,graded=len(gr),on_ast=sum(str(i) in r['atoms'] for i in gr),clauses=len(c['cover']),risk=c['risk'],verified=int(c['valid']),selected3=int(j+1 in r['selected']['3']['Formal'])))
  rows=[r for r in stats if r['data']==b]
  print(b,'hit, joint, failed siblings and exactly 1, upper3',sum(r['hit'] for r in rows),sum(r['joint'] for r in rows),sum(r['hit'] and r['failed']>0 for r in rows),sum(r['hit'] and r['failed']==1 for r in rows),sum(r['can_deliver3'] for r in rows))
  for c in (0,1):
   s=[r for r in rows if r['joint']==c and r['hit']]
   print('all joint',c,'tasks',len(s),'first3,self3,formal3',[sum(r[m] for r in s) for m in ['first3','self3','formal3']])
  v=[r for r in match if r['data']==b]
  print(b,'line links to calls/assertions/etc',sum(r['on_ast'] for r in v),sum(r['graded'] for r in v))
 for f in sorted(P('.').glob('*标注-12-20.json')):
  if f.name.startswith('示例'):continue
  for k,obj in read(f).items():
   for stage in ['review','evidence','extra','evidence.retry']:
    if stage not in obj or stage=='evidence.retry' and 'evidence' in obj:continue
    h=[a for a in obj[stage]['history'] if len(a)==4]
    call.append(dict(task=k,stage=stage,attempts=len(h),tokens=sum(int(x[2].replace(',','') or 0) for x in h)))
 for s in ['review','other']:
  t=[v for v in call if (v['stage']=='review')==(s=='review')]
  print(s,'attempts/tokens',sum(v['attempts'] for v in t),sum(v['tokens'] for v in t))
 write('调用统计',call);write('证据行核查',match);write('逐题缺陷与干扰',stats)
if __name__=='__main__':main()
