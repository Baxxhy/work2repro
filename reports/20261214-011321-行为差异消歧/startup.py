"""Summarize startup from public metadata without storing any generated code."""
from collections import Counter
from pathlib import Path
import json
import datetime
import sys
import time
from zoneinfo import ZoneInfo

root=Path(sys.argv[1])
run,=(root/'output/runs').iterdir()
meta=json.loads((run/'run_metadata.json').read_text())
for _ in range(35):
    decisions=[]
    for p in (root/'decisions').glob('*/decision.json'):
        try:
            decisions.append(json.loads(p.read_text()))
        except ValueError:
            continue
    generated=0
    failed=0
    for p in (run/'baseline_output/local_codex_gpt-6-luna').glob('*.json'):
        try:
            cert=json.loads(p.read_text()).get('certificates',{})
        except ValueError:
            continue
        if any(c.get('code','').strip() for c in cert.values()):
            generated+=1
        else:
            failed+=1
    audit=list((root/'audit').glob('*.json'))
    log=(root/'run.log').read_text(errors='replace')
    info=dict(time=datetime.datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),job=root.name,
              pid=int((root/'pid').read_text()),tasks=len(meta['spec_subset']),concurrency=meta['n_concurrent'],
              stages=meta['stages'],model='local_codex_gpt-6-luna',masked=len(audit),
              decisions=dict(Counter(d['status'] for d in decisions)),reasons=dict(Counter(d.get('reason','') for d in decisions if d['status']!='solved')),
              comparisons=sum(len(d.get('comparisons',[])) for d in decisions),
              witnesses=sum(not c['equivalent'] for d in decisions for c in d.get('comparisons',[])),
              exclusions=sum(len(d.get('removed',[])) for d in decisions),
              grounded=sum(len(d.get('grounded',[])) for d in decisions),
              generated=generated,empty=failed,errors=log.count('[ERROR]'))
    if audit:
        info['model']=json.loads(audit[0].read_text())['model']
    if generated and info['decisions'].get('solved') or info['errors'] or failed:
        break
    time.sleep(10)
print(json.dumps(info,indent=2))
