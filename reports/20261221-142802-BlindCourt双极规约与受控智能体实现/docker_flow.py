"""Controlled positive control. Uses real Docker and Z3, with scripted model replies."""
import json,sys,tempfile
from pathlib import Path
from dataclasses import replace
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'src'))
from blindcourt import *
from blindcourt.runtime import docker_runtime
s=BlindSpecInput("positive_control","Score must be at least 8.",["f"])
c=MustHoldClause("A",s.requirement,"True","x","score","","y > 8",value_type="int",target_symbol="f",input_binding="1")
part=EpistemicPartition([c],[FreeDOF("D","score","Any value above the minimum","A","f","return")])
draft="from public_score import f\ndef test_score(): assert f(1)==9"
fixed=draft.replace("==9",">=8")
class Model(MockLLMBackend):
    def retranslate(self,spec,texts):
        return [EpistemicPartition() if not text else EpistemicPartition([replace(c,relational_law='y > 8')]) for text in texts]
    def propose_side(self,packet,positive,disclosed):
        assert disclosed is None and 'assert' not in packet.rules_json
        return [WitnessCase('positive' if positive else 'negative','A','y_plus' if positive else 'y_minus','f','10' if positive else '7','controlled','1','D' if positive else None)]
def policy(obs,tools):
    if not obs['clauses']:return AgentAction('call_blind_challenger')
    if not obs['verified_evidence']:return AgentAction('verify_spec_with_z3')
    if any(x['kind']=='spec_boundary_mismatch' for x in obs['open_conflicts']):
        return AgentAction('update_shared_spec',{'clause_id':'A','relational_law':'y >= 8'})
    if 'audit_residuals_required' in obs['submit_blockers']:return AgentAction('audit_residuals')
    if not obs['has_test_code']:return AgentAction('author_tests')
    for role,tool in [('positive','call_defender'),('negative','call_attacker')]:
        if role not in obs['roles']:return AgentAction(tool)
    if not obs['probed_since_last_edit']:return AgentAction('run_counterfactual_probe')
    if obs['open_conflicts']:return AgentAction('edit_test',dict(new_code=fixed))
    return AgentAction('submit')
with tempfile.TemporaryDirectory() as td:
    root=Path(td);root.chmod(0o755)
    image='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
    rt=docker_runtime(image,root)
    rt.interface_only=True
    result=SpecGuidedAgent(Model(part,initial_code=draft),policy=policy,blind_judge=lambda r,q,y:y>=8,sandbox=rt).run(s)
    print(json.dumps(dict(metrics=result.metrics,actions=[(h['tool'],h['ok'],h['summary']) for h in result.audit_trace],suite=result.acceptance_suite),indent=2))
    assert result.metrics['effective_revision'] and result.metrics['spec_backtracks']==1 and result.acceptance_suite==fixed
