from pathlib import Path
import json,re,sys,tarfile
root=Path(__file__).resolve().parent
prompts=json.loads((root/'blind.json').read_text())
paths=json.loads((root/'paths.json').read_text())
with tarfile.open(sys.argv[1]) as tar:
    members={m.name.split('/',1)[1]:m for m in tar.getmembers() if m.isfile() and '/' in m.name}
    for i,path in enumerate(paths):
        doc=tar.extractfile(members[path]).read().decode()
        block=doc.split('Background:',1)[1].split('Scenario:',1)[0]
        background='\n'.join(line.strip() for line in block.splitlines() if re.match(r'^\s*(Given|And) ',line))
        assert background
        prompts[i]+='\nThe store has the following documented setup. Use this setup where relevant:\n'+background
(root/'background'/'blind.json').write_text(json.dumps(prompts,indent=2))
