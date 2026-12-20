"""Post-hoc test of whether predicted detection changes along relevant axes."""
from score import *
def analyze():
 records=read('反例与选例');out=[]
 for ds in ['SG','TE']:
  for k,t in sorted(load_states(ds).items()):
   ref='gold' if ds=='SG' else 'head'
   target=k.split('_')[-1] if ds=='SG' else 'base'
   others=[z['grid'] for v,z in t.items() if v not in (ref,target)]
   def succeeds(u):return evaluate(u,t[ref]['grid'],t[target]['grid'],others)['success']
   r=records[k]
   masks=r['masks']
   def signal(axis):
    return any(len({n in m for n in range(16) if GRID[n][1-axis]==idx})>1 for idx in range(4) for m in masks)
   enum=list(itertools.combinations(r['valid'],3))
   best=max(coverage(x,masks) for x in enum)
   winners=[u for u in enum if succeeds(u)]
   bestsets=[u for u in enum if coverage(u,masks)==best]
   assert best==r['coverage']['formal']
   good=sum(succeeds(u) for u in bestsets)
   out.append(dict(ds=ds,task=k,axis_i=int(signal(0)),axis_j=int(signal(1)),eligible=len(enum),best=best,optimal_triples=len(bestsets),successful_triples=len(winners),successful_optimal=good,highest_success_coverage=max((coverage(x,masks) for x in winners),default='')))
 write('反例目标复核',out)
 print('axis sensitivity',collections.Counter((x['axis_i'],x['axis_j']) for x in out))
 print('tasks with winning coverage-optimal sets',sum(x['successful_optimal']>0 for x in out))
 print('tasks with winning legal triples',[x for x in out if x['successful_triples']])
if __name__=='__main__':analyze()
