"""Independent toy examples. No external models, repositories or generated programs."""
import json
from unittest.mock import patch
from blindcourt import *
from blindcourt.models import BaseFailureTrace
from blindcourt.epistemic import HAS_Z3
from blindcourt.referee import _extract_test_bodies
from blindcourt.backends import BLIND_DEVIL_PROMPT
spec=BlindSpecInput('id','For x == 1 return the integer 1. Log message wording is free.',['f'])
def clause(n='isinstance(y,int)',a='',law=''):
 return MustHoldClause('c',spec.requirement,'x == 1','x','return',n,relational_law=law,sufficient_predicate=a)
def witness(y='1',kind='y_plus',x='1',**kw):
 return WitnessCase(kind,'c',kind,'f',y,'probe',input_binding=x,**kw)
def part(c=None,pos=None,neg=None,dof=False):
 return EpistemicPartition(must_hold=[c or clause()],free_dof=[FreeDOF('msg','log wording','only logs vary')] if dof else [],y_plus_witnesses=[pos] if pos else [],y_minus_witnesses=[neg] if neg else [])
ker=ThreeValuedEpistemicKernel()
tests=[]
def case(group,title,expected,actual,detail=None):
 tests.append(dict(group=group,title=title,expected=expected,actual=actual,meets=actual==expected,detail=detail))
def decide(p):
 t=ker.filter_and_certify(spec,p)
 return {w.kind:w.epistemic_state.value for w in t.y_plus_witnesses+t.y_minus_witnesses+t.rejected_witnesses}
case('control','explicit_positive','must_accept',decide(part(clause(a='y==1'),pos=witness()))['y_plus'])
case('control','necessary_violation','must_reject',decide(part(clause('y==1'),neg=witness('0','y_minus')))['y_minus'])
case('logic','unrelated_log_freedom_licenses_9',False,decide(part(pos=witness('9',dof_id='missing'),dof=True))['y_plus']=='must_accept')
case('logic','outside_precondition_x2','unknown',decide(part(clause('y==1'),neg=witness('2','y_minus','2')))['y_minus'])
case('logic','numeric_quote_swap',False,ker.verify_quote_grounding(BlindSpecInput('q','Return at least 20 items. Use at most 10 retries.',[]),'Return at least 10 items.'))
case('logic','bound_witness_schema',True,all(s in BLIND_DEVIL_PROMPT for s in ['sufficient_predicate','input_binding']))
queries=[]
orig=ker.check_numeric_law_consistency
def log(a,b,*args,**kwargs):
 result=orig(a,b,*args,**kwargs);queries.append([a,b,result]);return result
with patch.object(ker,'check_numeric_law_consistency',side_effect=log):
 out=ker.filter_and_certify(spec,part(clause('isinstance(y,int)','y==9','y==1'),pos=witness('9')))
case('logic','conflicting_positive_and_law_quarantined',True,bool(out.consistency_conflicts) and not out.y_plus_witnesses,dict(queries=queries,accepted=[w.value_expr for w in out.y_plus_witnesses],conflicts=out.consistency_conflicts))
case('logic','necessary_true_but_law_violated','must_reject',decide(part(clause(law='y==1'),neg=witness('9','y_minus')))['y_minus'])
s=ExecutableWitnessSandbox()
def run(code,w):
 v=s.evaluate_witnesses(code,[w]);return [(t.test_name,t.assertion_passed,t.flagged_issue,t.detail) for t in v]
ident='def f(x):return x\n'
for group,title,code,x in [('control','different_literals','assert f(1)==1 and f(2)==2','1'),('replay','1_vs_10','assert f(1)==1 and f(10)==10','1'),('replay','keyword','assert f(x=1)==1','x=1')]:
 v=run(ident+'def test_a(): '+code,witness(x=x))
 case(group,title,[True],[r[1] for r in v],v)
v=run(ident+'def test_a():\n if False: assert f(1)==1',witness('9','y_minus'))
case('replay','unreached_call_not_counted',False,any(t[2]=='weak_assertion' for t in v),v)
sg=ident+'def build_cases():return [1,2]\ndef check_case(case): assert f(case)==case'
v=run(sg,witness(x=None))
case('replay','sg_no_cross_case_false_alarm',False,any(t[2]=='over_constrained' for t in v),v)
v=run(sg,witness('9','y_minus'))
case('replay','sg_explicit_binding_reaches_first_case',[False],[t[1] for t in v if t[0]=='check_case[0]'],v)
b=MockLLMBackend(part(clause('y==1'),neg=witness('9','y_minus',None)),sg.replace('==case','>0').replace('[1,2]','[1]'),[sg.replace('[1,2]','[1]')])
r=BlindCourtHarness(b,max_rounds=1).run(spec)
case('guard','valid_sg_repair_accepted',True,'==case' in r.acceptance_suite and len(b.refine_calls)==1,dict(rollbacks=r.rollbacks,refine_calls=len(b.refine_calls)))
h=BlindCourtHarness(MockLLMBackend(part()))
for exc in ['IndexError','AssertionError']:
 verdict=h.adjudicate_base_conflicts(part(dof=True),[BaseFailureTrace('unrelated',exc,'')],[])
 case('base',exc+'_unrelated_clause','unknown',verdict['unrelated'].value)
draft='def expected():return 1\ndef test_keep():assert f(1)==expected()\ndef test_setup():assert g(3)\n'
def guard(label,new,group='guard'):
 b=MockLLMBackend(part(clause('y==1')),draft,[new])
 r=BlindCourtHarness(b,max_rounds=1).run(spec,base_failures=[BaseFailureTrace('test_keep','AssertionError','',observed_value_repr='9'),BaseFailureTrace('test_setup','TypeError','',reached_target=False)])
 assert len(b.refine_calls)==1 and 'test_keep' in r.protected_f2p_tests
 case(group,label,True,bool(r.rollbacks) and r.acceptance_suite==draft,dict(rollbacks=r.rollbacks,protected=r.protected_f2p_tests,candidate_accepted=r.acceptance_suite==new))
guard('changed_body_blocked',draft.replace('assert f(1)==expected()','assert True'),'control')
guard('changed_expected_helper',draft.replace('return 1','return 9'))
guard('skip_decorator','import pytest\n'+draft.replace('def test_keep','@pytest.mark.skip(reason="later")\ndef test_keep'))
old=MockLLMBackend(EpistemicPartition(),draft,[draft.replace('assert f(1)==expected()','assert True')])
r=BlindCourtHarness(old,max_rounds=1).run(spec,base_failures=[BaseFailureTrace('test_keep','IndexError',''),BaseFailureTrace('test_setup','AssertionError','')])
print(json.dumps(dict(z3=HAS_Z3,original_guard_probe=dict(refine_calls=len(old.refine_calls),protected=r.protected_f2p_tests,rollbacks=r.rollbacks),independent_query=orig('y==9','not (y==1)'),tests=tests),indent=1))
