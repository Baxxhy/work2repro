import csv
from pathlib import Path
rows=list(csv.DictReader((Path(__file__).parent/'逐项得分-12-04.csv').open()))
for unit in ['cents','dollars']:
    for order in ['ascending','descending']:
        group=[r for r in rows if r['unit']==unit and r['order']==order]
        suites={r['sample'] for r in group}
        assert len(group)==12 and len(suites)==3
        low=[r for r in group if r['total_dollars']=='20']
        others=[r for r in group if r['total_dollars']!='20']
        def correct(rs):
            return sum(r['correct']=='True' for r in rs)
        complete=sum(all(r['correct']=='True' for r in group if r['sample']==s) for s in suites)
        print(unit,order,'low',correct(low),'of',len(low),'others',correct(others),'of',len(others),'complete',complete,'of',len(suites))
