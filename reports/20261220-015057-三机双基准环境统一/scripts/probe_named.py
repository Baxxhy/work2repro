from pathlib import Path
import os,sys,json,csv,collections
root=Path.home()/'Baxxhy/BugReproduce'
site=root/sys.argv[2]
sys.path[:0]=[str(site.parent),str(site/'evaluation/vendor/swtbench'),str(site/'evaluation/vendor/swtbench/src')]
from project_path import bind_project
bind_project(site)
from brt6.evaluation import swtbench_runtime_compat as compat
os.environ['BRT_SWT_LOCAL_REPOS']=str(root/'swe_repos')
compat.install()
from src.exec_spec import make_exec_spec
from src.utils import get_test_directives
tested=0;added=0
for row in json.load(open(root/'brt6/data/official/swt276_official_eval.json')):
 i=row['instance_id']
 if not i.startswith('sphinx-doc__sphinx-'):continue
 row.update(golden_code_patch=row['patch'],golden_test_patch=row['test_patch'])
 spec=make_exec_spec(row)
 spec.test_directives=get_test_directives(row['test_patch'],spec.repo)
 for spec.compute_coverage in (True,False):
  cmd=spec.test_command
  adjusted=compat._sphinx_pytest_summary(i,cmd)
  if adjusted!=cmd:added+=1
  assert ' -rA ' in adjusted and adjusted.replace('-rA --color=no ','')==cmd,(i,cmd)
  tested+=1
print(sys.argv[2],tested,added)
