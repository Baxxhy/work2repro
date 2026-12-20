"""Reverse alphabetical pytest module order by explicitly supplying each test file."""
from pathlib import Path
source=Path('sg_runner.py').read_text()
inside=Path('inside.py').read_text()
needle="str(xml),td]"
assert inside.count(needle)==1
inside=inside.replace(needle,"str(xml),*sorted(map(str,p.glob('test_*.py')),reverse=True)]")
line="Path('inside.py').read_text()"
assert source.count(line)==1
exec(compile(source.replace(line,'rev_inside'),'sg_runner.py','exec'),dict(rev_inside=inside))
