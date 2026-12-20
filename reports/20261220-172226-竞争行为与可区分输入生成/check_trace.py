from score import *
def trace():
 obs=load_states('SG');sel=read('反例与选例')
 details=collections.defaultdict(dict)
 for k,state,r,values in map(json.loads,open('SG跟踪-12-20.jsonl')):
  assert obs[k][state]==r and state not in details[k]
  details[k][state]=values
 assert set(details)==set(obs)
 out=[]
 for k in sorted(details):
  versions=details[k]
  assert len(versions)==2
  r={'task':k}
  for name,u in dict(free=range(3),grid=range(16),**sel[k]['arms']).items():
   vec=[max(v['free' if name=='free' else 'grid'][n] for v in versions.values()) for n in u]
   r[name+'_direct']=vec.count(2);r[name+'_near_only']=vec.count(1)
  out.append(r)
 write('变异行复核',out)
 print('SG replay agrees for',sum(len(v)*19 for v in details.values()),'statuses')
 for name in ('free','grid','self','rule','greedy','formal'):
  print(name,'tasks hitting edited line',sum(r[name+'_direct']>0 for r in out),'near only',sum(r[name+'_near_only']>0 and not r[name+'_direct'] for r in out))
if __name__=='__main__':trace()
