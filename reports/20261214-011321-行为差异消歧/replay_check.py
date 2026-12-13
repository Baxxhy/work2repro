from pathlib import Path
import json
from difference import solve
from behavior import render
root=Path(__file__).parent
saved=json.loads((root/'smoke.json').read_text())
input_file,=Path('design1-20261209-020347-round2/plans').glob('*test_merge_antijoin.*_S17/input.json')
sources={'target':json.loads(input_file.read_text())['requirement'],
         **json.loads((root/'related.json').read_text())[input_file.parent.name]}
saved.update(solve(dict(plan=saved['plan'],sources=sources,evidence=saved['evidence'])))
assert saved['status']=='solved' and render(saved)
assert saved['comparisons'][0]['witness']
print(saved['comparisons'],saved['ignored'])
(root/'preflight.json').write_text(json.dumps(saved,indent=2))
