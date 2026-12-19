from pathlib import Path
import sys,json,os,csv
base=Path.home()/'Baxxhy/BugReproduce'
host=sys.argv[1]
os.environ['BRT_BENCH_OFFLINE']='1'
os.environ['HF_HUB_OFFLINE']='1'
os.environ['HF_DATASETS_OFFLINE']='1'
sys.path.insert(0,str(base/sys.argv[2]))
from tddbench.harness.bench_guard import bind
bind()
from tddbench.harness.test_spec import make_test_spec
from tddbench.harness import run_evaluation
tags={r['id']:r['tag'] for r in csv.DictReader(open('matrix.csv')) if r['scope']=='TDD'}
file=base/('brt6/Tait/data/tdd/official.json' if host=='local' else 'TDD-Bench-Verified/TDD_Bench.json')
results={}
for x in json.load(open(file)):
 i=x['instance_id']
 try:
  spec=make_test_spec(x)
  assert spec.instance_image_key==tags[i]
  assert next(line.split()[-1] for line in spec.repo_script_list if line.startswith('git reset --hard '))==x['base_commit']
  assert 'git show\n' not in spec.eval_script
  assert 'export LC_ALL=C.UTF-8' in spec.eval_script
  if i in ('psf__requests-1766','psf__requests-2317'):assert 'HTTPBIN_URL=' in spec.eval_script
  results[i]=True
 except Exception as e:
  results[i]=str(e)[:220] or type(e).__name__
Path('harness_results-'+sys.argv[2].replace('/','_')+'.json').write_text(json.dumps(results))
print(host,len(results),sum(x is True for x in results.values()),[k for k,v in results.items() if v is not True][:3])
