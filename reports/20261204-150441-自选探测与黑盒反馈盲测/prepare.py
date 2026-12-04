import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261204-144516*')
tasks=json.loads((source/'blind.json').read_text())
phase=sys.argv[1]
prompts=[]
for feedback in ([False] if phase=='probe' else [False,True]):
    for i,task in enumerate(tasks,1):
        task=task.split('Write one compact')[0]
        orig=(source/f'pred-{i:02}.json').read_text()
        base=task+'\nExisting four-case acceptance suite: '+orig+'\nAll four passed on the application. Quantities must be integers from 0 to 5 per product; baskets must be nonempty.'
        if phase=='probe':
            prompts.append(base+' Select four distinct baskets to query through the public application before finalizing this suite. You may use new baskets. Return JSON only: {"cases":[{"A":1,"B":0,"C":0,"X":0}, ...]}. No other tools.')
        else:
            probe=json.loads((root/'probe'/f'pred-{i:02}.json').read_text())['cases']
            results=list(csv.DictReader((root/'查询结果-12-04.csv').open()))
            response=[r['qualifies'] for r in results if int(r['suite'])==i]
            assert len(response)==len(probe)==4
            extra='\nApplication returned qualifies for each query, in order: '+json.dumps(response) if feedback else ''
            prompts.append(base+'\nSelected queries: '+json.dumps(probe)+extra+'\nReview the suite against the requirement. You may retain or replace any cases. Deliver four distinct baskets with expected results. Return JSON only: {"cases":[{"A":1,"B":0,"C":0,"X":0,"qualifies":false}, ...]}. No other tools.')
(root/phase/'blind.json').write_text(json.dumps(prompts,indent=2))
