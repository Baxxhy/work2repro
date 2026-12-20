"""Local probes only. Test scorer-relevant differences separately from logging."""
from blindcourt import *
from blindcourt.epistemic import HAS_Z3
from blindcourt.models import BaseFailureTrace
from blindcourt.backends import BLIND_DEVIL_PROMPT
import json
spec=BlindSpecInput('scope','If x == 1 return 1. Wording of log messages may vary.',['f'])
k=ThreeValuedEpistemicKernel()
def check(necessary,law,suff,output,kind='y_plus',dof=None):
 c=MustHoldClause('c',spec.requirement,'x==1','x','return',necessary,relational_law=law,sufficient_predicate=suff)
 w=WitnessCase('w','c',kind,'f',output,'probe',input_binding='1',dof_id='msg' if dof else None)
 p=EpistemicPartition(must_hold=[c],free_dof=[dof] if dof else [])
 getattr(p,kind+'_witnesses').append(w)
 r=k.filter_and_certify(spec,p)
 return dict(state=w.epistemic_state.value,reason=w.filter_reason,conflicts=r.consistency_conflicts)
out=dict(z3=HAS_Z3)
out['contradictory_value']=check('','y==1','y==9','9')
out['overbroad_backing']=check('','y==1','y==1 or y==9','1')
out['negative_relation']=check('isinstance(y,int)','y==1','','9','y_minus')
out['unscoped']=check('isinstance(y,int)','','','9',dof=FreeDOF('msg','log message','wording free'))
out['different_clause']=check('isinstance(y,int)','','','9',dof=FreeDOF('msg','log message','wording free',clause_id='another',target_symbol='other'))
out['same_scope_other_dimension']=check('isinstance(y,int)','','','9',dof=FreeDOF('msg','log message','wording free',clause_id='c',target_symbol='f'))
s=ExecutableWitnessSandbox()
for binding in ['1, 2','(1, 2)','x=bad_value']:
 code='def f(a,b): return a+b\ndef test_sum(): assert f(1,2)==3'
 w=WitnessCase('weak','sum','y_minus','f','9','mismatch',input_binding=binding)
 out['binding '+binding]=[vars(t) for t in s.evaluate_witnesses(code,[w])]
c=MustHoldClause('c',spec.requirement,'x==1','x','return','y==1')
p=EpistemicPartition(must_hold=[c])
out['other_observed_value']=BlindCourtHarness(MockLLMBackend(p)).adjudicate_base_conflicts(p,[BaseFailureTrace('test_unrelated','AssertionError','',observed_value_repr='2')],[])['test_unrelated'].value
out['prompt_fields']={field:(field in BLIND_DEVIL_PROMPT) for field in ('input_binding','sufficient_predicate','relational_law')}
print(json.dumps(out,indent=1))
