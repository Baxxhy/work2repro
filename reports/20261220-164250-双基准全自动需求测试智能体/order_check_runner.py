"""Reverse pytest module order, verify that ordering inside pytest and require a marker."""
from pathlib import Path
source=Path('sg_runner.py').read_text()
inside=Path('inside.py').read_text()
plugin="""from pathlib import Path
def pytest_collection_modifyitems(items):
 items.sort(key=lambda x:str(x.fspath),reverse=True)
 names=[str(x.fspath) for x in items]
 assert len(set(names))>=2 and names==sorted(names,reverse=True)
 (Path(__file__).parent/'ordered').write_text(str(len(items)))
"""
assert inside.count('  job=sp.run(')==1
inside=inside.replace('  job=sp.run(','''  (p/'order_check.py').write_text('''+repr(plugin)+''')
  env['PYTHONPATH']=td+':'+env.get('PYTHONPATH','')
  job=sp.run(''').replace("'pytest','-q'","'pytest','-p','order_check','-q'").replace('  if not xml.is_file()',"""  assert (p/'ordered').exists()
  if not xml.is_file()""")
line="Path('inside.py').read_text()"
assert source.count(line)==1
exec(compile(source.replace(line,'rev_inside'),'sg_runner.py','exec'),dict(rev_inside=inside))
