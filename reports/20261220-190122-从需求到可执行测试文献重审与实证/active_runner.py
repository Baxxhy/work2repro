from pathlib import Path
import sys
src=Path('sg_runner.py').read_text().replace('SG_probes.json','SG_active.json')
if sys.argv[1]=='pytest':src=src.replace('SG_active.json','SG_active_pytest.json').replace('inside.py','pytest_inside.py')
exec(compile(src,'sg_runner.py','exec'),dict())
