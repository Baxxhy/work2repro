"""Offline agent for the frozen 16 contracts. Outputs pytest plus decision trace, never reads benchmark labels."""
import argparse,json
from pathlib import Path
from contracts import all_tasks
from verifier import generate
D=Path(__file__).resolve().parent
def produce(k,policy='formal',checked=False):
 t=all_tasks[k];plan=generate(t);ids=plan['arms'][policy]
 changed=sorted(set(ids)-set(t['review']))
 trace=dict(task=k,requirement=t['contract'],policy=policy,assertions='audited' if checked else 'initial',
            before=plan['counterexamples']['review'],selected=ids,
            unresolved=[v for j,v in enumerate(t['faults']) if not any(t['witness'][i][j] for i in ids)],
            added_to_review=changed,dropped_from_review=sorted(set(t['review'])-set(ids)))
 mod=('sg' if k.startswith('S') else 'te')+('_checked' if checked else '_tests')
 src=(D/(mod+'.py')).read_text()
 src=src.split('\ndef evaluate(pool):')[0]
 src+='\nimport pytest\n@pytest.mark.parametrize("case",'+repr([t['pool'][i] for i in ids])+')\ndef test_obligation(case):\n run('+repr(k)+',case)\n'
 compile(src,k,'exec')
 return trace,src
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('task',choices=sorted(all_tasks))
 p.add_argument('--policy',choices=['draft','review','formal','greedy','enumerate'],default='formal')
 p.add_argument('--checked',action='store_true')
 p.add_argument('--out',type=Path,required=True)
 a=p.parse_args()
 trace,src=produce(a.task,a.policy,a.checked)
 a.out.mkdir(parents=True,exist_ok=True)
 name=a.task+'_'+a.policy+('_checked' if a.checked else '')
 (a.out/('test_'+name+'.py')).write_text(src)
 (a.out/(name+'.json')).write_text(json.dumps(trace,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(trace,ensure_ascii=False))
