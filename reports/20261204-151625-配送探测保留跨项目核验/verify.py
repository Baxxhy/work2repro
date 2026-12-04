import json,sys
from pathlib import Path
sys.argv[1:]=['score']
from experiment import root,cases,observe,actual
results=json.loads((root/'原生执行-12-04.json').read_text())
expected_failed=set()
boundary_correct=set()
for suite in range(1,13):
    for j,c in enumerate(cases(root/'review',suite),1):
        value,boundary=observe(suite,c)
        if actual(suite,c)!=value:
            expected_failed.add((suite,j))
        elif boundary:
            boundary_correct.add((suite,j))
normal=set(map(tuple,results['normal']['failed_ids']))
strict=set(map(tuple,results['strict']['failed_ids']))
assert normal==expected_failed
assert strict-normal==boundary_correct
print('normal',len(normal),'strict',len(strict),'new failures',len(strict-normal))
