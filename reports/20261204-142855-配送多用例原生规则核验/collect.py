"""Export only case IDs, pass/fail, and numeric counts from local Behat logs."""
import json,re
from pathlib import Path
out={}
for mode in ('normal','strict'):
    log=Path(mode+'.log').read_text()
    counts=re.search(r'^(\d+) scenarios \((\d+) passed, (\d+) failed\)',log,re.M)
    assert counts
    failed=set()
    for i,line in re.findall(r'suite142855_(\d+)\.feature:(\d+) \(on line \d+\)',log):
        f=next(Path('native-workspace/repo/features/shop/shipping/applying_shipping_method_rules').glob('suite142855_'+i+'.feature'))
        m=re.fullmatch(r'\s*Scenario: suite-(\d+)-case-(\d+)',f.read_text().splitlines()[int(line)-1])
        assert m and m[1]==i
        failed.add((int(i),int(m[2])))
    n,p,f=map(int,counts.groups())
    assert n==24 and len(failed)==f
    out[mode]=dict(cases=n,passed=p,failed=f,failed_ids=sorted(failed))
print(json.dumps(out,indent=2))
