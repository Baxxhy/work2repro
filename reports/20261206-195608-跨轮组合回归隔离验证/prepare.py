from pathlib import Path
import json
root=Path(__file__).resolve().parent
source,=root.parent.glob('20261206-195030*')
full=json.loads((source/'blind.json').read_text())[1]
checklist=' Before returning, plan how the suite checks newly changed behavior, still applicable prior behavior, and the effect of using rules from different stages together.'
(root/'blind.json').write_text(json.dumps([full,full+checklist]*2,indent=2))
