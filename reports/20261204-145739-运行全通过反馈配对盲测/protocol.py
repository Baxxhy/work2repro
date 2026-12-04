from pathlib import Path
import json
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261204-144516*')
original=json.loads((source/'blind.json').read_text())
prompts=[]
for feedback in (False,True):
    for i,task in enumerate(original,1):
        suite=(source/f'pred-{i:02}.json').read_text()
        review='Review the existing acceptance suite against the requirement. You may retain or replace any cases. Return the four cases you would deliver.'
        result='Run results on the application: case 1 PASS, case 2 PASS, case 3 PASS, case 4 PASS.' if feedback else ''
        prompts.append('\n'.join([task,'Existing suite:',suite,result,review]))
(root/'blind.json').write_text(json.dumps(prompts,indent=2))
