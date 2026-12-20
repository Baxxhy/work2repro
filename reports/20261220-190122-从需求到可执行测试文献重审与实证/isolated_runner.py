from pathlib import Path
src=Path('sg_runner.py').read_text().replace("SG_probes.json","SG_pytest.json").replace("inside.py","pytest_inside.py")
exec(compile(src,'sg_runner.py','exec'),dict())
