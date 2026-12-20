from pathlib import Path
src=Path('sg_runner.py').read_text().replace('SG_probes.json','SG_hybrid.json')
exec(compile(src,'sg_runner.py','exec'),dict())
