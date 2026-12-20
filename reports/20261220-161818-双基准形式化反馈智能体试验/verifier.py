"""Finite-domain suite verification. No project or evaluation inputs."""
import json,csv,itertools,hashlib,sys
from pathlib import Path
import z3 as z
D=Path(__file__).resolve().parent
def dump(f,o):
 (D/f).write_text(json.dumps(o,ensure_ascii=False,indent=1,sort_keys=True)+'\n')
def table(f,data):
 with (D/f).open('w') as w:
  writer=csv.DictWriter(w,fieldnames=list(data[0]),lineterminator='\n')
  writer.writeheader();writer.writerows(data)
def generate(task):
 pool,review=task['pool'],task['review']
 assert len(pool)==8 and len(set(review))==len(review)==3 and set(review)<=set(range(8))
 faults=task['faults'];n=len(faults)
 assert len(set(faults))==n
 hit=[set(i for i,b in enumerate(row) if b) for row in task['witness']]
 assert len(hit)==8 and all(len(r)==n for r in task['witness'])
 union=lambda s:set().union(*(hit[i] for i in s))
 def rank(s):
  return (len(union(s)),len(set(s)&set(review)),sum(1<<(7-i) for i in s))
 greedy=[]
 for _ in range(3):
  greedy.append(max((i for i in range(8) if i not in greedy),key=lambda i:rank(greedy+[i])))
 # The verification query searches for a single alternative still accepted on all selected inputs.
 fault=z.Int('fault')
 def counter(s):
  v=z.Solver()
  v.add(fault>=0,fault<n,*[fault!=j for i in s for j in hit[i]])
  xs=[]
  while v.check()==z.sat:
   k=v.model()[fault].as_long();xs.append(k);v.add(fault!=k)
  assert v.check()==z.unsat
  return sorted(xs)
 before=counter(review)
 pick=[z.Bool('case%d'%i) for i in range(8)]
 opt=z.Optimize();opt.add(z.PbEq([(p,1) for p in pick],3))
 covered=[z.Or(*[pick[i] for i in range(8) if j in hit[i]]) for j in range(n)]
 value=z.Sum([z.If(q,1,0) for q in covered])
 overlap=z.Sum([z.If(pick[i],1,0) for i in review])
 tie=z.Sum([z.If(p,1<<(7-i),0) for i,p in enumerate(pick)])
 opt.maximize(value*1024+overlap*256+tie)
 assert opt.check()==z.sat
 m=opt.model()
 best=[i for i,p in enumerate(pick) if z.is_true(m.eval(p))]
 cert=z.Solver();cert.add(*opt.assertions(),value>len(union(best)))
 assert cert.check()==z.unsat
 enum=list(max(itertools.combinations(range(8),3),key=rank))
 assert best==enum
 arms={'draft':[0,1,2],'review':sorted(review),'greedy':sorted(greedy),'formal':best,'enumerate':enum}
 return dict(arms=arms,coverage={k:len(union(s)) for k,s in arms.items()},faults=n,
             counterexamples={phase:[faults[j] for j in js] for phase,js in [('review',before),('formal',counter(best))]},
             unreachable=[faults[j] for j in counter(range(8))],optimal='unsat')
if __name__=='__main__':
 import contracts
 plans={k:generate(t) for k,t in contracts.all_tasks.items()}
 dump('约束与输入-12-20.json',contracts.all_tasks)
 dump('冻结选择-12-20.json',plans)
 print('Z3',z.get_version_string())
 for k,p in plans.items():print(k,p['arms']['review'],p['arms']['formal'],p['coverage'],p['counterexamples'],p['unreachable'])
