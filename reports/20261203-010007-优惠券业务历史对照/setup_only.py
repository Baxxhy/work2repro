from pathlib import Path
import json,sys
from pilot import prepare,generate,apply
from readback_helpers import add_reference
root=Path(sys.argv[1]).resolve()
name=sys.argv[2]
cell=prepare(root,name)
p=cell/'prompt.txt'
p.write_text(p.read_text()+"\nFor this diagnostic, implement ONLY the missing Given step 'the customer bought a single :product using :coupon coupon'. Restore the business state through real project code. All later browsing, deletion, and assertion steps will be supplied by the evaluator. Use a new class named CouponPurchaseSetupContext. Provide its complete PHP and any necessary wiring.\n")
answer=generate(cell,1)
apply(cell,answer)
add_reference(cell,name)
