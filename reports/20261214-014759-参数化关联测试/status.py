"""Read the new job only; distinguish solved, attached, and persisted certificates."""
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path
import sys
import time

root=Path(sys.argv[1])
run,=(root/'output/runs').iterdir()
meta=json.loads((run/'run_metadata.json').read_text())

def read(path):
    return json.loads(path.read_text())

def snapshot():
    decisions=[read(p) for p in root.glob('decisions/*/decision.json')]
    bindings=[read(p) for p in root.glob('decisions/*/binding.json')]
    audit=[read(p) for p in root.glob('audit/*.json')]
    certs=[read(p) for p in (run/'baseline_output/local_codex_gpt-6-luna').glob('*.json')]
    code=[v['code'] for r in certs for v in (r.get('certificates') or {}).values() if v.get('code','').strip()]
    return dict(timestamp=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),directory=root.name,
                active=Path('/proc', (root/'pid').read_text().strip()).exists(),
                tasks=len(meta['spec_subset']),stages=meta['stages'],workers=meta['n_concurrent'],
                models=sorted({v['model'] for v in audit}),audited=len(audit),
                status=Counter(v['status'] for v in decisions),
                fallback=Counter(v.get('reason','') for v in decisions if v['status']=='fallback'),
                sensitive=sum(bool(v.get('sensitive')) for v in decisions),
                certain=sum(bool(v.get('certain')) for v in decisions),
                strict_gain=sum(bool(v.get('relation')) for v in decisions),
                typed_bindings=sum(bool(v.get('attached')) for v in bindings),
                relational_bindings=sum(bool(v.get('relation')) for v in bindings),
                persisted_assertions=sum('_param_original = check_case' in v for v in code),
                generated=len(code),empty=len(certs)-len(code),errors=(root/'run.log').read_text().count('[ERROR]'))

for _ in range(28):
    try:
        info=snapshot()
        if info['persisted_assertions'] or info['errors'] or info['empty'] or not info['active']:
            break
    except json.JSONDecodeError:
        pass
    time.sleep(10)
print(json.dumps(snapshot(),indent=2))
