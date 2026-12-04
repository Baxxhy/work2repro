import csv,json,sys
from decimal import Decimal
from pathlib import Path
here=Path(__file__).resolve().parent
truth=json.loads((here/'商城核验-12-04.json').read_text())
assert truth['passed']==truth['scenarios']==4
fees=dict(zip([20,30,50,80],truth['fee_cents'],strict=True))
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['sample','order','unit','total_dollars','raw_fee','fee_cents','expected_cents','correct'])
for s in json.loads((here/'design.json').read_text()):
    rows=json.loads((here/f"pred-{s['index']:02}.json").read_text(),parse_float=Decimal)['cases']
    assert len(rows)==4
    for (cheap,exp),r in zip(s['carts'],rows,strict=True):
        total=20*cheap+30*exp
        assert type(r['fee']) in (int,Decimal)
        fee=Decimal(r['fee'])*(100 if s['unit']=='dollars' else 1)
        writer.writerow([s['index'],s['order'],s['unit'],total,r['fee'],fee,fees[total],fee==fees[total]])
