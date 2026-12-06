import json
from pathlib import Path
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261206-195608*')
full=json.loads((source/'blind.json').read_text())[0].removesuffix(' No tools.')
prompts=[]
for tools in (False,True):
    for i in range(1,5):
        draft=(source/f'pred-{i:02}.json').read_text()
        prompt=full+'\nExisting draft: '+draft+'\nReview and revise this draft. The final four examples must be useful for accepting the cumulative requirements. You may replace examples.'
        if tools:
            prompt+=' You can query the running compliant implementation in this work directory. Run python3 probe.py with a JSON array of up to eight objects as the single quoted argument. Each object contains "ignore" and "glob" keys. For example: python3 probe.py \'[{"ignore":null,"glob":null}]\'. Keep your final answer in the requested JSON format. Use the shell only for these queries.'
        else:
            prompt+=' Review using only the information provided. No tools.'
        prompts.append(prompt)
(root/'blind.json').write_text(json.dumps(prompts,indent=2))
