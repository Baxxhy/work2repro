"""Export only case IDs, pass/fail, and numeric counts from local Behat logs."""
import json,re
from pathlib import Path
out={}
for mode in ('normal','strict'):
    log=Path(mode+'.log').read_text()
    counts=re.search(r'^(\d+) scenarios \((\d+) passed, (\d+) failed\)',log,re.M)
    if not counts:
        all_passed=re.search(r'^48 scenarios \(48 passed\)',log,re.M)
        assert all_passed
        out[mode]=dict(cases=48,passed=48,failed=0,failed_ids=[])
        continue
    failed=set()
    for i,line in re.findall(r'suite151625_(\d+)\.feature:(\d+) \(on line \d+\)',log):
        f=next(Path('verified-workspace/repo/features/shop/shipping/applying_shipping_method_rules').glob('suite151625_'+i+'.feature'))
        m=re.fullmatch(r'\s*Scenario: new-(\d+)-case-(\d+)',f.read_text().splitlines()[int(line)-1])
        assert m and m[1]==i
        failed.add((int(i),int(m[2])))
    n,p,f=map(int,counts.groups())
    assert n==48 and len(failed)==f
    out[mode]=dict(cases=n,passed=p,failed=f,failed_ids=sorted(failed))
print(json.dumps(out,indent=2))
