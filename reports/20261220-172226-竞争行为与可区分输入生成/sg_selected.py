"""Replay just the three formal tests (without unselected grid points or other arms)."""
from pathlib import Path
source=Path('sg_runner.py').read_text().replace("SG_probes.json","SG_formal.json")
inside=Path('inside.py').read_text().replace("16 if a=='grid' else 3","3")
assert '16 if' not in inside
source=source.replace("Path('inside.py').read_text()","selected")
exec(compile(source,'sg_runner.py','exec'),dict(selected=inside))
