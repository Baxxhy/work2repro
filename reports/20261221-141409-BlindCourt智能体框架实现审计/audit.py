"""Offline contract probes. Invoke from work2 with PYTHONPATH=. and Python -B."""
import json,sys,tempfile,contextlib,io
from pathlib import Path
from unittest.mock import patch
from blindcourt import (AgentAction, BlindCourtToolBox, BlindSpecInput, CodexCLIBackend, EpistemicPartition,
                        MockLLMBackend, MustHoldClause, SharedSpecBoard, SpecGuidedAgent, SpecMutationVerifier)
from blindcourt.epistemic import HAS_Z3
from blindcourt.cli import main
from blindcourt.models import BaseFailureTrace
rows=[]
def check(name,passed,**details):
    rows.append(dict(check=name,meets=bool(passed),details=details))
s=BlindSpecInput("demo","The score is at least 8.",["f"],"reference CODE_A2")
code="def test_value():\n    assert f(1) >= 8\n"
def clause(cid='A',law='y > 8',cond='True'):
    return MustHoldClause(cid,s.requirement,cond,'x','score','',law)
v=SpecMutationVerifier()
oracle=lambda req,q,y:y>=8
a=v.verify_clause(s,clause(),oracle)
check('control_boundary',not a.is_valid and any(x['value']==8 for x in a.mismatches),used_z3=a.used_z3,mismatches=a.mismatches)
b=v.verify_clause(s,clause(),lambda *args:None)
check('unknown_is_not_verified',not b.is_valid,verified=b.is_valid,probes=len(b.boundary_probes),plus=len(b.generated_y_plus),minus=len(b.generated_y_minus))
c=v.verify_clause(s,clause(law='len(y) > 0'),lambda *args:None)
check('no_probe_is_not_verified',not c.is_valid,verified=c.is_valid,probes=len(c.boundary_probes))
def box(cs=(),draft=code,judge=oracle,backend=None):
    return BlindCourtToolBox(SharedSpecBoard(s,EpistemicPartition(must_hold=list(cs)),draft),backend or MockLLMBackend(EpistemicPartition()),blind_judge=judge)
def do(t,tool,**args):
    return t.execute(AgentAction(tool,args),len(t.board.history)+1)
t=box()
check('control_no_probe_submit',not do(t,'submit').ok)
ctx=do(t,'inspect_context',query='reference')
view=json.dumps(t.board.summarize(2))
check('context_reaches_next_step','CODE_A2' in view,tool_got_excerpt='CODE_A2' in str(ctx.data),policy_got_excerpt='CODE_A2' in view)
t=box(draft="def test_empty():\n    assert True\n")
q=do(t,'run_counterfactual_probe')
check('empty_spec_no_real_probe',not do(t,'submit').ok,summary=q.summary,submitted=t.submitted)
t=box([clause('A'),clause('B','y >= 8')])
do(t,'verify_spec_with_z3',clause_id='A')
was=len(t.board.blocking_conflicts())
do(t,'verify_spec_with_z3',clause_id='B')
check('other_clause_preserves_conflict',was==1 and len(t.board.blocking_conflicts())==1,before=was,after=len(t.board.blocking_conflicts()))
t=box([clause(law='y >= 8')])
do(t,'verify_spec_with_z3')
def count(t):return len(t.board.partition.y_plus_witnesses)+len(t.board.partition.y_minus_witnesses)
before=count(t)
do(t,'update_shared_spec',clause_id='A',mark_unknown=True)
check('drop_stale_witnesses',before>0 and count(t)==0,before=before,after=count(t),clauses=len(t.board.partition.must_hold))
t=box([clause(law='y >= 8',cond='x == 1')],draft='def test_other():\n    assert f(2) == 0\n')
do(t,'verify_spec_with_z3')
do(t,'run_counterfactual_probe')
issues=[i.kind for i in t.board.blocking_conflicts()]
check('respect_precondition',not issues,conflicts=issues,bindings=[w.input_binding for w in t.board.partition.y_plus_witnesses])
t=box([clause(law='y >= 8')],draft='def test_other():\n    assert g(2) == 0\n')
do(t,'verify_spec_with_z3')
do(t,'run_counterfactual_probe')
hits=sum(q.assertion_passed is not None for q in t.board.witness_verdicts)
check('unmatched_not_clean',not do(t,'submit').ok,attempts=len(t.board.witness_verdicts),decisive=hits,submitted=t.submitted)
t=box(backend=MockLLMBackend(EpistemicPartition(),initial_code='def test_other():\n    assert True\n'))
t.board.protected_f2p.add('test_value')
res=do(t,'author_tests')
check('protect_on_reauthor','test_value' in t.board.current_test_code,author_ok=res.ok,protected=sorted(t.board.protected_f2p))
def simulated_cli(mode,reply,extra=()):
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        (d/'s.json').write_text(json.dumps(s.__dict__))
        args=['cli','--spec-json',str(d/'s.json'),'--out-dir',str(d),'--orchestration',mode,*extra]
        with patch.object(sys,'argv',args),patch.object(CodexCLIBackend,'_invoke',side_effect=reply),contextlib.redirect_stdout(io.StringIO()):
            main()
        result=json.loads((d/'audit_report.json').read_text())
        return result['metrics'],bool((d/'test_acceptance.py').read_text().strip())
metric,exported=simulated_cli('workflow',['{}',code,code],['--max-rounds','7'])
check('control_workflow_seventh_action',metric['submitted_cleanly'] and metric['steps_taken']==7,steps=metric['steps_taken'])
metric,exported=simulated_cli('workflow',['{}',code,code])
check('workflow_reaches_submit',metric['submitted_cleanly'],steps=metric['steps_taken'],submitted=metric['submitted_cleanly'],exported=exported)
metric,exported=simulated_cli('agent',[json.dumps(dict(tool='author_tests')),code]+[json.dumps(dict(tool='inspect_context'))]*5)
check('unsubmitted_not_exported',not exported,submitted=metric['submitted_cleanly'],exported=exported)
# Reuse a frozen generated draft, do not execute repository code or send it to a model.
r=Path(__file__).resolve().parent.parent
for task in ('0339-004','0339-008','0340-003','0340-007'):
    folder=next(r.glob('20261221-014145-*/.work/'+task),None)
    if not folder:continue
    obj=json.loads((folder/'review.json').read_text())
    part=obj['partition']
    assert not (part['y_plus_witnesses'] or part['y_minus_witnesses'])
    draft=json.loads((folder/'draft.json').read_text())['code']
    doc=(r.parent/'benchmarks/testexplora-local/out'/task/'prompt.txt').read_text().partition('## Test Entry Points')[2].partition('## Requirements for the generated unit tests')[0].strip()
    spec=BlindSpecInput(task,doc,json.loads((r.parent/'benchmarks/testexplora-local/out'/task/'meta.json').read_text())['entries'])
    base=json.loads((folder/'base0.json').read_text())['items']
    fail=[BaseFailureTrace(k,'AssertionError' if 'assert' in v[1].lower() else 'Failed',v[1]) for k,v in base.items() if v[0]=='fail']
    assert len(fail)==1
    name=fail[0].test_name
    def run_policy(obs,tools):
        return AgentAction(['call_blind_challenger','verify_spec_with_z3','run_counterfactual_probe','submit'][obs['step']-1])
    backend=CodexCLIBackend()
    with patch.object(backend,'_invoke',side_effect=[json.dumps(part)]):
        out=SpecGuidedAgent(backend,policy=run_policy,blind_judge=lambda *a:None,max_steps=4).run(spec,initial_test_code=draft,base_failures=fail)
    check(task+'_keep_zero_arg',name in out.acceptance_suite,accepted_nonempty=bool(out.acceptance_suite.strip()),submitted=out.metrics['submitted_cleanly'],verified=out.metrics['verified_clauses'],quarantined=out.metrics['quarantined_tests'],to_exploration=name in out.exploratory_suite)
print(json.dumps(dict(has_z3=HAS_Z3,passed=sum(int(i['meets']) for i in rows),total=len(rows),results=rows),ensure_ascii=False,indent=2))
