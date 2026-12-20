"""Local controlled examples. Do not execute any external candidate code."""
import json
from blindcourt import *
from blindcourt.epistemic import HAS_Z3
from blindcourt.models import BaseFailureTrace
ker=ThreeValuedEpistemicKernel()
tests=[]
def probe(name,expected,actual,detail=None):
 tests.append(dict(name=name,expected=expected,actual=actual,meets=actual==expected,detail=detail))
def spec(quote):return BlindSpecInput('toy',quote,['f'])
for title,text,quote,expected in [
 ('signed_equal','Return -5.','Return -5.',True),
 ('operator_change','Require y >= 10.','Require y < 10.',False),
 ('sign_change','Return -5.','Return 5.',False),
 ('unicode_verbatim','返回原字符串','返回原字符串',True)]:
 probe(title,expected,ker.verify_quote_grounding(spec(text),quote),[text,quote])
r='If x == 1 return 1.'
c=MustHoldClause('c',r,'x == 1','x','return','y == 1')
for name,bind,expected in [('matching','1','must_reject'),('outside','2','unknown'),('unbound',None,'unknown'),('two_args','2,3','unknown'),('unknown_var','x=missing','unknown')]:
 w=WitnessCase('w','c','y_minus','f','9','different number',input_binding=bind)
 ker.filter_and_certify(spec(r),EpistemicPartition(must_hold=[c],y_minus_witnesses=[w]))
 probe(name,expected,w.epistemic_state.value,dict(binding=bind,pre=ker._check_precondition(c,w),reason=w.filter_reason))
text='For x == 1 return the integer 1. Log message wording may vary.'
doc=spec(text)
def part(channel):
 obligation=MustHoldClause('l',text,'x == 1','x','log','isinstance(y, str)')
 degree=FreeDOF('d','log wording','permitted',clause_id='l',target_symbol='f',observable='log')
 witness=WitnessCase('w','l','y_plus','f',repr('other wording'),'log text',input_binding='1',observable=channel,dof_id='d')
 return EpistemicPartition(must_hold=[obligation],free_dof=[degree],y_plus_witnesses=[witness])
for chan in ['return','log']:
 p=ker.filter_and_certify(doc,part(chan))
 probe('certify_'+chan,chan=='log',bool(p.y_plus_witnesses))
draft='def f(x):\n print("initial wording")\n return x\ndef test_ok():\n assert f(1) == 1\n'
back=MockLLMBackend(part('log'),draft,[draft])
result=BlindCourtHarness(back,max_rounds=1).run(doc)
probe('log_does_not_change_return',False,any(v.flagged_issue=='over_constrained' for v in result.witness_verdicts),dict(rewrites=len(back.refine_calls),verdicts=[vars(v) for v in result.witness_verdicts]))
print(json.dumps(dict(has_z3=HAS_Z3,tests=tests),indent=1,ensure_ascii=False))
