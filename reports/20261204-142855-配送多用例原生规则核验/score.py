"""Independent expected values derived from the published store configuration."""
from pathlib import Path
import csv,json,sys
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['suite','case','cart_cents','low_boundary','high_boundary','correct_reference','model_expected','normal_correct'])
for i in range(1,7):
    rows=json.loads(Path(f'pred-{i:02}.json').read_text())['cases']
    assert len({(r['cheap'],r['expensive']) for r in rows})==len(rows)==4
    for j,r in enumerate(rows,1):
        assert all(type(r[k]) is int and r[k]>=0 for k in ['cheap','expensive']) and 1<=r['cheap']+r['expensive']<=10
        high=5000 if i%2 else 3000
        total=2000*r['cheap']+high*r['expensive']
        if i%2:
            actual=sorted(['DHL']+(['Below $29.99'] if total<=2999 else [])+(['Above $50'] if total>=5000 else []))
            expected=sorted(r['methods'])
        else:
            actual=100 if total>=3000 else 1000
            expected=r['fee_cents']
        writer.writerow([i,j,total,total==2999,total==high,actual,expected,actual==expected])
