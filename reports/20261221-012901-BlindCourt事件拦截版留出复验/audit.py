"""Offline review. No model, repository execution or benchmark evaluation."""
import json,sys,ast,csv,hashlib
from pathlib import Path as P
from unittest.mock import patch
from blindcourt import *
from blindcourt.models import BaseFailureTrace
from blindcourt.epistemic import HAS_Z3
spec=BlindSpecInput('probe','Return the input integer unchanged.',['f'])
def w(kind='y_plus',v='1'):
 return WitnessCase('w' if kind=='y_plus' else 'z','c',kind,'f',v,'audit')
def clause(pred='isinstance(y,int)',**args):
 return MustHoldClause('c',spec.requirement,'x == 1','x','return',pred,**args)
def part(pred='isinstance(y,int)',**kw):
 return EpistemicPartition(must_hold=[clause(pred)],**kw)
ker=ThreeValuedEpistemicKernel()
sand=ExecutableWitnessSandbox()
tests=[]
def probe(title,expected,actual):
 tests.append(dict(name=title,expected=expected,actual=actual,meets=expected==actual))
def state(p):
 t=ker.filter_and_certify(spec,p)
 return [a.epistemic_state.value for a in t.y_plus_witnesses+t.y_minus_witnesses+t.rejected_witnesses]
probe('necessary_only_positive_for_x1_y9',False,state(part(y_plus_witnesses=[w(v='9')]))==['must_accept'])
probe('empty_negative_predicate',False,state(part('',y_minus_witnesses=[w('y_minus')]))==['must_reject'])
probe('conflicting_labels_same_observation',False,set(state(part('',y_plus_witnesses=[w()],y_minus_witnesses=[w('y_minus')])) )=={'must_accept','must_reject'})
probe('changed_quote_number',False,ker.verify_quote_grounding(BlindSpecInput('q','Return at least 20 items.',[]),'Return at least 10 items.'))
code='def test_a():\n assert f(1)==1\n'
probe('direct_control',True,sand.evaluate_witnesses(code,[w()])[0].assertion_passed)
probe('SG_factory_detect_weak',True,any(i.flagged_issue=='weak_assertion' for i in sand.evaluate_witnesses('def build_cases():return [1]\ndef check_case(case): assert f(case)>0',[w('y_minus','2')])))
probe('fixture_ready',True,sand.evaluate_witnesses('def test_x(tmp_path): assert f(1)==1',[w()])[0].assertion_passed)
probe('different_inputs_correct_test_flagged',False,any(i.flagged_issue=='over_constrained' for i in sand.evaluate_witnesses(code+' assert f(2)==2\n',[w()])))
probe('wrong_receiver_flagged',False,any(i.flagged_issue for i in sand.evaluate_witnesses('''class Other:
 def f(self,x): return x
other=Other()
def test_a():assert other.f(2)==2''',[w()])))
probe('helper_missing_replay_falsely_passes',False,any(i.flagged_issue=='weak_assertion' for i in sand.evaluate_witnesses('from audit_absent_module_691 import require_equal\ndef test_a(): require_equal(f(1),1)',[w('y_minus','2')])))
toggle=EpistemicPartition(must_hold=[clause(toggle_arg='enabled')])
probe('unrelated_toggle',True,any(i.kind=='missing_switch_contrast' for i in CausalContrastAuditor().audit(spec,toggle,'def test_a():\n f(1,enabled=True)\n unrelated(2,enabled=False)')))
empty=EpistemicPartition()
h=BlindCourtHarness(MockLLMBackend(empty))
for exc in ['IndexError','AssertionError']:
 probe('no_evidence_'+exc,'unknown',h.adjudicate_base_conflicts(empty,[BaseFailureTrace('a',exc,'')],[])['a'].value)
draft='def test_keep(): assert f(1)==1\ndef test_other(): assert f(2)==2\n'
changed='def test_keep(): assert True\ndef test_other(): assert True\n'
b=MockLLMBackend(empty,draft,[changed]);r=BlindCourtHarness(b,max_rounds=1).run(spec,base_failures=[BaseFailureTrace('test_keep','IndexError',''),BaseFailureTrace('test_other','AssertionError','')])
probe('protected_body_retained',True,'f(1)' in r.acceptance_suite)
p=part('y==1',y_plus_witnesses=[w()],y_minus_witnesses=[w('y_minus','2')])
p.must_hold[0].relational_law='y == 1'
bad='def test_a():assert f(1)==0\n'
with patch.object(ker,'check_numeric_law_consistency',wraps=ker.check_numeric_law_consistency) as spy:
 r=BlindCourtHarness(MockLLMBackend(p,bad,[code]),kernel=ker,max_rounds=1).run(spec)
 num=spy.call_count
 probe('positive_repair_control',True,r.acceptance_suite==code and not r.rollbacks)
probe('numeric_law_reaches_z3_helper',True,num>0)
class Recorder(CodexCLIBackend):
 def _invoke(self,prompt,allow_tools=False):
  self.prompt=prompt;self.allow=allow_tools
  return '{}' if 'INPUT SPEC (BLINDFOLDED)' in prompt else code
backend=Recorder(allow_repo_tools=True)
backend.build_blind_epistemic_partition(BlindSpecInput('q','plain',['f'],repo_context='NOT_PUBLIC_SENTINEL'))
probe('blind_prompt_hides_context',True,not backend.allow and 'NOT_PUBLIC_SENTINEL' not in backend.prompt)
p.y_plus_witnesses[0].value_expr='4319153'
backend.refine_tests(spec,p,bad,[],[ClauseVerdict('test_a','w','y_plus',False,'over_constrained')],[],[])
probe('refiner_sees_concrete_value',True,'4319153' in backend.prompt)
print(json.dumps(dict(python=sys.version.split()[0],has_z3=HAS_Z3,helper_calls=num,direct_z3_control=ker.check_numeric_law_consistency('y>0','y<0'),tests=tests),indent=1))
