from pathlib import Path
import json
h=Path(__file__).resolve().parent
orig=json.loads(next(h.parent.glob('20261204-142855*/blind.json')).read_text())[1]
cent=orig.replace('fee_cents','fee')
dollar=cent.replace('integer US cents','integer US dollars')
assert 'integer US dollars' in dollar
(h/'free/blind.json').write_text(json.dumps([cent,dollar]*3,indent=2))
