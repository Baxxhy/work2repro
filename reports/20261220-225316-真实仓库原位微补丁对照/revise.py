from design import *
from draft import parse as module,DRAFT
REVIEW=DRAFT+"""
Revise the existing public pytest test program once. Keep the same obligation and scenario IDs with their intended behavior, correct test inputs, API use, schema modes, and assertions that are too strict or weak. Use real public API calls. Each submitted scenario must make an actual call and assert a specific requirement. No skips, unconditional acceptance, test deletion, catching unrelated exceptions or tautologies. Prefer assertions robust to legitimate variation. The only allowed inspect import is from inspect import Parameter. If candidate execution feedback is available, p1 and p2 are tentative conforming behaviors, n1 and n2 are plausible one-fault versions. Use their execution as fallible evidence. A failure can also be caused by a wrong patch or missing framework component. Aim for all positive outcomes accepted and each faulty version rejected by some submitted assertion. Do not fit to errors or use implementation details. Without feedback, reason from the contract and review the draft yourself. Return one Python module only."""
def revise(k):
 a=sys.argv[1];p=read('SG_api.json')[k]['Dual'];ctx=context(k);ids=p['cases']
 feedback=None
 if a=='Micro':
  data=dict(map(json.loads,open('原位初验-12-20.jsonl')))[k]
  feedback={w:r['items'][k]['Dual'] for w,r in data.items()}
 inp=dict(context=ctx['context'],requirement=ctx['text'],public_name=ctx['target'],args=ctx['args'],api=read('公开签名-12-20.json'),methods=read('时间接口-12-20.json'),draft=p['code'].split('\ndef test_scenario_')[0],submitted=ids,feedback=feedback)
 src=ask(Path('.work')/k,a,REVIEW,inp,module)
 for i in ids:
  src+=f"\ndef test_scenario_{i}():\n    y = observe({i})\n    assert accept({i}, y) is True, 'observation rejected'\n"
 compile(src,'test','exec')
 print(k,a,flush=True)
 return k,dict(code=src,cases=ids)
if __name__=='__main__':dump(sys.argv[1]+'.json',parallel(revise))
