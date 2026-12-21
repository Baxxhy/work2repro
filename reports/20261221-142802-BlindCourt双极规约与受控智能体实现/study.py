"""Run generation with no access to scoring. Arm caches are keyed by exact model input."""
from concurrent.futures import ProcessPoolExecutor
from replay import *
from blindcourt import SpecGuidedAgent,AgentAction
from blindcourt.runtime import docker_runtime
from blindcourt.coverage import text_variants
import traceback,threading
image='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
class Research(Trial):
    mutation_limit=2
    def author_causal_tests(self,s,p):return emit(self,s,p)
    def refine_tests(self,spec,partition,current_test_code,**feedback):
        review=dict(current=current_test_code,task='Repair only the supported discrepancies; retain informative calls and all protected tests. Return full revised module.')
        review['feedback']=json.loads(json.dumps(feedback,default=lambda x:x.__dict__))
        return emit(self,spec,partition,review)
    def retranslate(self,spec,texts):
        # Independent retranslation, without access to original partitions, tests or prompts.
        from dataclasses import replace
        return [self.build_blind_epistemic_partition(replace(spec,requirement=t)) for t in texts]
    def _invoke(self,prompt,allow_tools=False):
        stamp(self.k,self.mode,self.arm,self.spent+1,prompt[:20])
        return super()._invoke(prompt,False)
    def decide_next_action(self,obs,available_tools):
        # Enforce prerequisites. The model can change direction after observing conflicts.
        recent=obs['recent_actions']
        used={r['tool'] for r in recent}
        def choose(name):return dict(tool=name,args={},rationale='Harness prerequisite')
        if obs['remaining_steps']<=1 or (self.spent>=plan['max_calls'] and obs['probed_since_last_edit']):return choose('submit')
        if self.spent>=plan['max_calls'] and obs['has_test_code']:return choose('run_counterfactual_probe')
        if not recent:return choose('call_blind_challenger')
        if recent[-1]['tool']=='call_blind_challenger' and self.arm!='no_fid':return choose('audit_residuals')
        if recent[-1]['tool']=='update_shared_spec' and recent[-1]['ok'] and self.arm!='no_fid':return choose('audit_residuals')
        if any(c['clause_id'] not in obs['verified_evidence'] for c in obs['clauses']) and self.arm!='no_fid' and recent[-1]['tool']!='verify_spec_with_z3':return choose('verify_spec_with_z3')
        if not obs['has_test_code'] and 'author_tests' not in used:return choose('author_tests')
        if obs['has_test_code']:
            if 'positive' not in obs['roles'] and self.arm!='no_positive' and recent[-1]['tool']!='call_defender':return choose('call_defender')
            if 'negative' not in obs['roles'] and recent[-1]['tool']!='call_attacker':return choose('call_attacker')
            if not obs['probed_since_last_edit'] and recent[-1]['tool']!='run_counterfactual_probe':return choose('run_counterfactual_probe')
        obs['budget_model_calls']=plan['max_calls']-self.spent
        if obs['submit_blockers'] and self.spent<plan['max_calls']:
            raw=super().decide_next_action(obs,available_tools)
            if raw.get('tool')=='submit' or not any(a['tool']==raw.get('tool') and a['args']==raw.get('args',{}) for a in recent[-2:]):
                return raw
        return choose('submit')
def execute(k,mode,arm):
    f=path(k)/(mode+'-'+arm+'.json')
    if f.exists():return
    if arm=='baseline':baseline(k,mode);return
    b=Research(k,arm,mode)
    if mode=='blackbox':
        clean=D/'.blank';clean.mkdir(exist_ok=True)
        rt=docker_runtime(image,clean)
    else:
        rt=IsolatedRuntime(lambda data:run(k,data),sg(k))
    rt.base_aware=mode=='aware'
    engine=SpecGuidedAgent(b,mode='workflow' if arm=='workflow' else 'agent',blind_judge=b,
        sandbox=rt,ablation='full' if arm=='workflow' else arm,max_steps=plan['steps'])
    r=engine.run(spec(k))
    src=r.to_dict()
    src.update(code=r.acceptance_suite,draft=r.verification['original'],events=b.events)
    save(f,src)
    stamp(k,mode,arm,'done',r.metrics)
def job(x):
    k,mode,arm=x
    try:execute(k,mode,arm)
    except Exception as e:
        stamp(k,mode,arm,'ERROR',str(e)[-220:])
        (path(k)/(mode+'-'+arm+'.error')).write_text(traceback.format_exc())
def schedule(stage,arms,workers):
    jobs=[(k,mode,arm) for arm in arms for mode in ['masked','aware','blackbox'] for k in plan[stage] if (mode=='masked')==sg(k)]
    with ProcessPoolExecutor(workers) as pool:list(pool.map(job,jobs))
if __name__=='__main__':
    schedule(sys.argv[1],sys.argv[2].split(','),int(sys.argv[3]))
