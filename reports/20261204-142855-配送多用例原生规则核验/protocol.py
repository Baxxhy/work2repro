import json
from pathlib import Path
old=next(Path('..').glob('20261204-142229*/background/blind.json'))
stories=json.loads(old.read_text())[6:8]
prompts=[]
for i in range(3):
 for j,story in enumerate(stories):
    prefix='Write four concrete acceptance examples for this store requirement. Use the documented jacket prices, methods and rules. Every cart contains 1 to 10 units in total, chosen from the two documented jackets. Use integer quantities. Free to choose four distinct cart contents. Do not use tools.\n'
    output=' {"cases":[{"cheap":integer,"expensive":integer,"methods":["exact method names"]}, ...]}. List all available methods.' if j==0 else ' {"cases":[{"cheap":integer,"expensive":integer,"fee_cents":integer}, ...]}. Assert the eligible estimated shipping fee in integer US cents.'
    prompts.append(prefix+story.split('No tools.\n',1)[1]+'\nReturn JSON only:'+output)
Path('blind.json').write_text(json.dumps(prompts,indent=2))
