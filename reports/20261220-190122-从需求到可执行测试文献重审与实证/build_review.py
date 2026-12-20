import json,freeze
from pathlib import Path
tests={}
for k,v in json.load(open('SG_review.json')).items():
 d=Path('.suites')/k;d.mkdir(parents=True,exist_ok=True);tests[k]={}
 for a,s in v.items():
  freeze.parse(s)
  tests[k][a]=freeze.module(s,'diag')
  (d/('test_revised_'+a+'.py')).write_text(tests[k][a])
Path('SG_review_pytest.json').write_text(json.dumps(tests))
