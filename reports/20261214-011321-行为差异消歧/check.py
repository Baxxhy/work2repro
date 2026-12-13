import json
from pathlib import Path
from difference import solve
from behavior import compile_spec,render
from isolated import ask

plan=dict(variables=[dict(name='x',role='in',type='int'),dict(name='y',role='out',type='bool')],
          domain=True,common=True,candidates=[
          dict(constraint=['=','y',['>','x',0]]),dict(constraint=['=','y',['>=','x',0]]),
          dict(constraint=['=','y',['not',['<','x',0]]])],
          properties=[dict(constraint=['implies',['>','x',0],'y']),dict(constraint='y')])
case=dict(plan=plan,sources={'doc':'Zero is included.'},evidence=[])
result=solve(case)
assert result['comparisons'][0]['witness']['x']=='0' and result['comparisons'][2]['equivalent'],result
assert len(result['entailed'])==1 and len(result['unresolved'])==2
fact=dict(source='doc',quote='Zero is included.',constraint=['implies',['=','x',0],'y'])
assert solve(dict(case,evidence=[fact]))['kept']==[1,2]
assert solve(dict(case,evidence=[dict(fact,quote='invented')]))['kept']==[0,1,2]
assert solve(dict(case,evidence=[fact,dict(fact,constraint=['implies',['=','x',0],['not','y']])]))['status']=='fallback'
assert solve(dict(case,plan=dict(plan,domain='y')))['status']=='fallback'
print('solver regressions passed',flush=True)
old=Path('design1-20261209-020347-round2/plans')
p,=old.glob('*test_merge_antijoin.*_S17/input.json')
data=json.loads(p.read_text())
root=Path(__file__).parent
links=json.loads((root/'related.json').read_text())[p.parent.name]
example=dict(text=data['requirement'],signatures=data['target_signatures'],sources={'target':data['requirement'],**links})
result=compile_spec(example,lambda instructions,payload:ask(Path.home()/'.local/bin/codex','gpt-6-luna',instructions,payload))
(root/'smoke.json').write_text(json.dumps(result,indent=2))
assert result['status']=='solved' and render(result),result.get('reason')
print('real S17',result['status'],len(result['comparisons']),len(result['grounded']))
