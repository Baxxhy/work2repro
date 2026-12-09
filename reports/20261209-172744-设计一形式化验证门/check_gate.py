"""Offline regressions for proof polarity, repair locality and byte-for-byte fallback."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from fv_gate import finish,init_report,write,review,validate_patch
from z3_verifier import solve

spec="vars={'result': z3.Int('result')}\npre_cond=True\npost_cond=vars['result'] >= 0"
plan={'deterministic_rules':[dict(id='R1',z3_encodable=True,z3_spec=spec,evidence_span='nonnegative',source_excerpt='nonnegative')],'ambiguity_slots':[],'out_of_scope':[]}
data={'target_signatures':['def target():'],'requirement':'nonnegative'}
code='def test_target():\n    result = target()\n    assert result > 0\n'
fixed=code.replace('> 0','>= 0')
assert solve(dict(spec=spec,alternative=spec.replace('>=','>')))['model']=={'result':'0'}
assert solve(dict(spec=spec,alternative=spec))['status']=='unsat'
assert solve(dict(spec='__import__("os").getcwd()',alternative=spec))['status']=='skip'
with TemporaryDirectory() as tmp:
    dest=Path(tmp)
    write(dest/'fv_blueprint.json',plan);write(dest/'input.json',data)
    write(dest/'fv_report.json',init_report())
    assert finish(dest,code,lambda *_:fixed)==fixed
    diag=json.loads((dest/'fv_report.json').read_text())
    assert diag['modified_flag'] and diag['z3_checked_asserts']==1
    assert diag['z3_sat_counterexamples'][0]['model']=={'result':'0'}
    write(dest/'fv_report.json',init_report())
    assert finish(dest,fixed,lambda *_:1/0)==fixed
    write(dest/'fv_report.json',init_report())
    assert finish(dest,code,lambda *_:'not valid python :')==code
    write(dest/'fv_report.json',init_report())
    assert finish(dest,'invalid (',lambda *_:1/0)=='invalid ('
assert not validate_patch(code,fixed.replace('target()\n','unrelated()\n'),[{'line':3,'kind':'boundary'}])
print('offline gate regressions passed')
factory="""target = clamp
def build_cases():
    yield {'args': (3,), 'kwargs': {}}
def check_case(case):
    value = target(*case['args'], **case['kwargs'])
    assert value > 0
"""
factory_plan=dict(plan,deterministic_rules=[dict(plan['deterministic_rules'][0],z3_spec=spec.replace("{'result':","{'x':z3.Int('x'),'result':"))])
factory_report=init_report()
assert review(factory,factory_plan,{'target_signatures':['def clamp(x):'],'requirement':'nonnegative'},lambda *_:1/0,factory_report)[0]['model']['x']=='3'
assert factory_report['z3_checked_asserts']==1
before='def test_error():\n    with pytest.raises(ValueError, match="exact"):\n        target()\n'
assert validate_patch(before,before.replace(', match="exact"',''),[dict(line=2,kind='exception_match')])
assert not validate_patch(before,before.replace('ValueError, match="exact"','Exception'),[dict(line=2,kind='exception_type')])
assert not validate_patch(code,'def test_target():\n    result = target()\n',[dict(line=3,kind='scope')])
print('factory, exception lattice and nonempty-oracle checks passed')
scope_plan=dict(deterministic_rules=[{'id':'R1','source_excerpt':'must be positive'},{'id':'R2','source_excerpt':'must have a length'}],ambiguity_slots=[],out_of_scope=['other fields'])
def scope_judge(instruction,payload):
    if 'excluded_and_unsupported' in instruction:
        return json.dumps(dict(excluded_and_unsupported='length' not in payload['evidence_span']))
    return json.dumps(dict(flag=True,kind='scope',counterexample='another allowed field'))
assert review(code,scope_plan,data,scope_judge,init_report())==[]
print('scope deletion veto passed')
