"""Post-hoc bounded verifier. Generate executable patches only for predicates with a distinguishing witness."""
from pathlib import Path as P
import z3 as z,json,hashlib
from verifier import table
D=P(__file__).resolve().parent
records=[]
def choose(task,env,domain,good,checks):
 # good identifies compliance with the individual obligation. Never consult program outputs.
 states=[domain,good]
 for q in (good,z.Not(good)):
  s=z.Solver();s.add(domain,q);assert s.check()==z.sat
 for name,pred in checks:
  out={}
  for label,query in [('reject_allowed',z.And(good,z.Not(pred))),('accept_bad',z.And(z.Not(good),pred))]:
   s=z.Solver();s.add(domain,query);result=s.check()
   assert result!=z.unknown
   out[label]='unsat' if result==z.unsat else ' '.join(str(v)+'='+str(s.model().eval(v,model_completion=True)) for v in env)
  records.append(dict(task=task,checker=name,**out))
  if all(a=='unsat' for a in out.values()):return name
 raise ValueError(task)
# One computed field in an otherwise empty model. Key choice is under test only for S18.
key,match,exists=z.Bools('alias_key target_value present')
for sid in ('S15','S20','S21','S18'):
 goal=z.And(exists,match) if sid!='S18' else z.And(exists,match,key)
 checks=[('pinned',z.And(exists,key,match)),('anykey',exists),('sole',z.And(exists,match))]
 selected=choose(sid,[exists,key,match],z.BoolVal(True),goal,checks)
 assert selected==('pinned' if sid=='S18' else 'sole')
# In strict failure scenarios, the first partial chunk must never have been emitted.
err,leak=z.Bools('ValueError partial_chunk_yielded')
v=choose('1232',[err,leak],z.BoolVal(True),z.And(err,z.Not(leak)),[('raises',err),('strict_trace',z.And(err,z.Not(leak)))])
assert v=='strict_trace'
# Unordered equality, and typed parsing, as controls where the original check suffices.
same,unique,lst,order=z.Bools('same_set no_duplicate list same_order')
goal=z.And(same,unique,lst)
assert choose('0254',[same,unique,lst,order],z.BoolVal(True),goal,[('set_length',z.And(lst,unique,same))])=='set_length'
val,typ=z.Bools('same_value same_type')
assert choose('0095',[val,typ],z.BoolVal(True),z.And(val,typ),[('typed',z.And(typ,val))])=='typed'
table('断言反例-12-20.csv',records)
sg=(D/'sg_tests.py').read_text()
old="assert props.get(alias or 'total',{}).get(attr)==expected"
assert sg.count(old)==1
sg=sg.replace(old,"assert len(props)==1 and next(iter(props.values())).get(attr)==expected")
te=(D/'te_tests.py').read_text()
assert te.count('out=list(stream)')==1
te=te.replace('out=list(stream)','''out=[]
   for chunk in stream:
    if strict and b is not None:assert len(chunk)==b
    out.append(chunk)''')
for file,src in [('sg_checked.py',sg),('te_checked.py',te)]:
 compile(src,file,'exec')
 (D/file).write_text(src)
print('Checked templates instantiated',len(records))
