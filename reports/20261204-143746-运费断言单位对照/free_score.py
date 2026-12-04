import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent/'free'
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['suite','unit','cheap','expensive','total_dollars','model_in_cents','expected_cents','correct','four_distinct_carts'])
for i in range(1,7):
    cases=json.loads((root/f'pred-{i:02}.json').read_text())['cases']
    assert len(cases)==4
    distinct=len({(r['cheap'],r['expensive']) for r in cases})==4
    for r in cases:
        a,b,value=[r[k] for k in ('cheap','expensive','fee')]
        assert all(type(n)==int for n in (a,b,value)) and min(a,b)>=0 and 1<=a+b<=10
        total=a*20+b*30
        cents=value if i%2 else value*100
        truth=100 if total>=30 else 1000
        w.writerow([i,'cents' if i%2 else 'dollars',a,b,total,cents,truth,cents==truth,distinct])
