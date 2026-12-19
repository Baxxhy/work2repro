"""Compile the constrained model decisions into ordinary unittest cases."""
import csv,json,itertools
from pathlib import Path
from typed import measure
def evaluate(sid,cases):
 violations=0
 false=0
 if sid=='S17':
  missing={(False,-1),(True,-1),(False,0),(True,1)}
  for hidden,flag,a in cases:
   missing.discard((hidden,flag))
   expected=not hidden if flag==-1 else flag==1
   for metadata,seen in itertools.product([True,False],repeat=2):
    ok={'shown':seen,'hidden':not seen,'metadata':seen==metadata,'skip':True}[a]
    violations+=int(ok and seen!=expected)
    false+=int(not ok and seen==expected)
 else:
  missing=set(itertools.product([True,False],repeat=2))
  for x,d,k,a in cases:
   expected=x+d!=k
   if d==0 or (x!=k)!=expected:missing.discard((d!=0,expected))
   for seen in (True,False):
    ok=a=='skip' or (a=='pass')==seen
    violations+=int(ok and seen!=expected)
    false+=int(not ok and seen==expected)
 return violations,false,len(missing)
def compile_case(sid,r):
 if sid=='S17':
  h,f,a=r
  name='_total' if h else 'total'
  kw={-1:'',0:'(repr=False)',1:'(repr=True)'}[f]
  check={'shown':'self.assertTrue(visible)','hidden':'self.assertFalse(visible)','metadata':f"self.assertEqual(visible, bool(Model.model_computed_fields['{name}'].repr))",'skip':'pass'}[a]
  return f"""        class Model(BaseModel):
            @computed_field{kw}
            @property
            def {name}(self) -> int:
                return 7
        visible = '{name}=' in repr(Model())
        {check}
"""
 x,d,k,a=r
 init='validate_as(int)'+(f'.transform(lambda x: x + ({d}))' if d else '')
 check={'pass':f'adapter.validate_python({x})','reject':f'with self.assertRaises(ValidationError):\n            adapter.validate_python({x})','skip':'pass'}[a]
 return f"""        p = {init}.not_eq({k})
        adapter = TypeAdapter(Annotated[int, p])
        {check}
"""
rows=list(csv.DictReader(open('约束对照-12-20.csv')))
assert len(rows)==6
writer=csv.writer(open('独立穷举-12-20.csv','w'),lineterminator='\n')
writer.writerow(['id','arm','cases','accepts_violation','rejects_allowed','missing'])
for arm in ['initial','review','formal']:
 src="""import unittest
from typing import Annotated
from pydantic import BaseModel, computed_field, TypeAdapter, ValidationError
from pydantic.experimental.pipeline import validate_as

class RequirementTests(unittest.TestCase):
"""
 for row in rows:
  if row['arm']!=arm:continue
  sid=row['id'];p=json.loads(row['cases'])
  a,b,c=evaluate(sid,p['cases'])
  assert [i[0] for i in measure(sid,p)]==[i[0] for i in json.loads(row['issues'])]
  assert a+b+c==len(measure(sid,p))
  writer.writerow([sid,arm,len(p['cases']),a,b,c])
  for i,r in enumerate(p['cases']):
   src+=f'    def test_{sid}_{i}(self):\n'+compile_case(sid,r)+'\n'
 src+="if __name__ == '__main__':\n    unittest.main()\n"
 compile(src,arm,'exec')
 Path('suite_'+arm+'.py').write_text(src)
