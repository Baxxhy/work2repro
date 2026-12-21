"""Post-hoc diagnosis of one frozen SG draft. No grading access, no label-driven edits."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'src'))
from blindcourt import *
from env import spec,remote,Trial,path,plan,read
from blindcourt.roles import unpack
from blindcourt.runtime import IsolatedRuntime
k=next(t for t in plan['contest'] if t.startswith('astropy__'))
row=read(path(k)/'masked-full.json')
partition=unpack(json.loads(read(path(k)/(row['events'][0]['prompt']+'.json'))['answer']))
board=SharedSpecBoard(spec(k),partition,row['draft'])
judge=Trial(k)
runner=IsolatedRuntime(lambda p:remote(k,'probe',**p)['masked'],True)
box=BlindCourtToolBox(board,judge,blind_judge=judge,sandbox=runner)
def step(tool,**args):return box.execute(AgentAction(tool,args),len(board.history)+1)
step('verify_spec_with_z3')
during=list(board.reports.values())
for item in list(board.open_conflicts):
    if item.detail.startswith('literal_alignment_required'):
        step('update_shared_spec',clause_id=item.clause_id,align_literals=True)
step('verify_spec_with_z3')
step('run_counterfactual_probe')
print(json.dumps(dict(task=k,before=during,after=board.reports,actions=[x.tool for x in board.history],
    observations=[dict(id=v.witness_id,test=v.test_name,passed=v.assertion_passed,issue=v.flagged_issue) for v in board.witness_verdicts],
    model_calls=judge.spent),indent=2))
