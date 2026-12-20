"""Exhaustive bounded examples. No reference execution, benchmark tests or hidden mutations are loaded."""
from itertools import combinations, product
from fractions import Fraction
from statistics import median
from pathlib import Path
import csv
D=Path(__file__).parent


def solve(name, seeds, inputs, old, obs, legal, faulty):
 # Each row represents a complete deterministic world, shared across calls.
 # An observation is a Boolean/public scalar. Legal traces set the decision region.
 assert legal and faulty and seeds and old
 rows=list(legal.items())+list(faulty.items())
 n=len(legal)
 all_x=seeds+inputs
 all_q={**old,**obs}
 tab={(i,x,q):f(x,world(x)) for i,(_,world) in enumerate(rows)
      for x in all_x for q,f in all_q.items()}
 def separate(xs,qs):
  sig=[tuple(tab[i,x,q] for x in xs for q in qs) for i in range(len(rows))]
  admissible=set(sig[:n])
  missed=[rows[i][0] for i in range(n,len(rows)) if sig[i] in admissible]
  # In this demo every legal input-observer pair must return True for every legal world.
  # Thus the classifier here is literally the original conjunction, extended solely by selected tests.
  assert admissible=={(True,)*(len(xs)*len(qs))}
  assert missed==[rows[i][0] for i in range(n,len(rows)) if all(sig[i])]
  return missed
 def provenance(xs,qs):
  # An exact finite collision witness for each surviving pair.
  return [(g,b) for g in range(n) for b in range(n,len(rows))
          if not any(tab[g,x,q]!=tab[b,x,q] for x in xs for q in qs)]
 def best(allow_x,allow_q):
  for total in range(0,(len(inputs) if allow_x else 0)+(len(obs) if allow_q else 0)+1):
   for nq in range(0,min(total,len(obs) if allow_q else 0)+1):
    if total-nq>(len(inputs) if allow_x else 0): continue
    for dx in combinations(inputs,total-nq):
     for dq in combinations(obs,nq):
      xs=seeds+dx;qs=tuple(old)+dq
      if not separate(xs,qs):
       assert not provenance(xs,qs)
       return total,dx,dq
  return None
 # Skip exponential search when the full library has a collision.
 def opt(ax,aq):
  if separate(seeds+(inputs if ax else ()),tuple(old)+(tuple(obs) if aq else ())):return None
  return best(ax,aq)
 survived=separate(seeds,tuple(old))
 assert survived
 onlyx,onlyq,both=[opt(*a) for a in [(True,False),(False,True),(True,True)]]
 group=('证据不足' if both is None else '均可单改' if onlyx and onlyq else '只改输入可解' if onlyx else '只改观测可解' if onlyq else '必须联合改')
 pairs=provenance(all_x,tuple(all_q))
 for axis,xs,qs in [('原测试',seeds,tuple(old)),('穷尽输入',all_x,tuple(old)),('穷尽观测',seeds,tuple(all_q)),('穷尽联合',all_x,tuple(all_q))]:
  for gi,bi in provenance(xs,qs):
   collisions.append(dict(task=name,space=axis,legal=rows[gi][0],suspect=rows[bi][0],calls=len(xs),observers=len(qs)))
 print(name,group,'survivors',survived,'choice',both,'remaining collisions',pairs[:3])
 return dict(task=name,legal=n,faults=len(faulty),survivors=len(survived),old_inputs=len(seeds),input_candidates=len(inputs),new_observers=len(obs),input_only=(onlyx or ['-'])[0],observer_only=(onlyq or ['-'])[0],joint=(both or ['-'])[0],diagnosis=group,chosen_inputs=repr(both[1]) if both else '',chosen_observers=repr(both[2]) if both else '')
cases=[];collisions=[]
# Reference laws are explicit hypotheses. No assignment is learned from the benchmark.
seq=((1,2,3),(4,4))
pool=tuple(x for x in product(range(1,5),repeat=3) if x not in seq)
good={'median':median}
bad={'mean':lambda x:Fraction(sum(x),len(x)),'midrange':lambda x:Fraction(min(x)+max(x),2),'middle_position':lambda x:x[len(x)//2]}
value={'is_median':lambda x,y:y==median(x)}
cases.append(solve('中位数',seq,pool,value,{},good,bad))
cases.append(solve('长度不等',((1,2),(2,1)),((1,3),(3,1),(2,4)),{'raises':lambda x,y:y},{},
 {'required':lambda x:True},{'adjacent':lambda x:abs(x[0]-x[1])==1,'x_smaller':lambda x:x[0]<x[1]}))
# All variants mention the original number. The allowed recommendation need not be identical.
warning={'mentions':lambda t,y:str(t) in y[0]}
fields={'enough':lambda t,y:y[1]>=t}
cases.append(solve('建议值绑定',(300,),(120,240),warning,fields,
 {'exact':lambda t:(f'timeout {t}, suggest {t}',t),'larger':lambda t:(f'{t} per request, total {t+30}',t+30)},
 {'smaller':lambda t:(f'timeout {t}, suggest {t-10}',t-10)}))
# Input and observer necessity: constant type for all inputs and identical values on seeds.
cases.append(solve('中位数仅验类型',seq,pool,{'number':lambda x,y:isinstance(y,(int,float,Fraction))},value,good,bad))
# A requirement that says nothing about order cannot exclude a permutation.
cases.append(solve('未规定顺序',(1,),(2,),{'members':lambda x,y:frozenset(y)=={x,x+1}},{'length':lambda x,y:len(y)==2},
 {'forward':lambda x:(x,x+1),'reverse':lambda x:(x+1,x)}, {'suspect_reverse':lambda x:(x+1,x)}))
assert [a['diagnosis'] for a in cases]==['只改输入可解','只改输入可解','只改观测可解','必须联合改','证据不足']
with (D/'有限模型验证-12-20.csv').open('w',newline='') as f:
 wr=csv.DictWriter(f,fieldnames=cases[0]);wr.writeheader();wr.writerows(cases)

with (D/'未区分行为对-12-20.csv').open('w',newline='') as f:
 wr=csv.DictWriter(f,fieldnames=collisions[0]);wr.writeheader();wr.writerows(collisions)

