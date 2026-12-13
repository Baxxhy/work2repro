"""Check actual emitted assertions using the benchmark's factory replay."""
import json
from pathlib import Path
import tempfile
from eval_pipeline.factory_oracle_driver import replay
from parameterized import attach, derive
from relational_smt import solve

plan=dict(variables=[dict(name='x',role='in',type='int'),dict(name='y',role='out',type='bool')],
          domain=['and',['>=','x',0],['<=','x',7]],options=['3','5'],
          phi=['=','y',['>=','x',['if',['=','theta',0],3,5]]],shared=True,scope_keys=[])
result=solve(plan)
assert result['status']=='solved' and result['distance']==1,result
result['plan']=plan
assert result['search']==[dict(k=2,sat=True)] and result['relation']
assert {p['x'] for p in result['relation']['inputs']}=={3,4}
assert not set.intersection(*map(set,result['compatible_options']))
assert not solve(dict(plan,shared=False))['relation']
assert not solve(dict(plan,scope_keys=['x']))['relation']
assert not solve(dict(plan,phi=['=','y',['>=','x',3]]))['sensitive']
assert solve(dict(plan,phi=['invalid','x']))['status']=='fallback'
assert solve(dict(plan,variables=plan['variables'][1:],options=[],domain=['and'],phi='y'))['certain']['inputs']==[{}]
assert solve(dict(plan,options=[],domain=['in','x',[0,1,2]],phi='y'))['certain']
assert solve(dict(plan,options=[]))['status']=='fallback'
assert solve(dict(plan,variables=[dict(plan['variables'][0],type='bool'),plan['variables'][1]],
                  domain=['in','x',[0,1]],phi=['=','y','x']))['certain']
tri=dict(plan,options=['0','1','2'],domain=['in','x',0,1,2],
         phi=['or',['not','y'],['!=','x','theta']])
three=solve(tri)
assert three['search']==[dict(k=2,sat=False),dict(k=3,sat=True)],three
assert not derive({'target':'local'},lambda *_:json.dumps(dict(plan,focus='local',scope_quote='absent')))['relation']
case="""
def build_cases():
    yield {'args': (0,), 'kwargs': {}}
def check_case(case):
    assert target(0) is False
def _sg_observe(probes):
    return [{'y':target(p['x'])} for p in probes]
"""
out=[]
boundary=result['certain']['inputs'][0]['x']
for expression in ['x >= 3','x >= 5','x >= 4','x == 3 or x >= 5',f'(x >= 3) != (x == {boundary})']:
    code='def target(x):\n    return '+expression+'\n'+case
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'example.py'
        path.write_text(attach(code,result))
        outcome=replay(str(path),testbed=tmp)
        out.append([expression,outcome['kind'],outcome.get('error')])
assert [r[1] for r in out]==['passed','passed','assertion','assertion','assertion'],out
print(json.dumps(dict(pair=result,triple=three,driver=out),indent=2))
