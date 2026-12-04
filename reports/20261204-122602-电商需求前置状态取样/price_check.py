"""Paired arithmetic checks of stated cart outcomes, in cents, not the shop runtime."""
import json
from pathlib import Path
def coupon(original, first_discount, threshold, coupon_discount, use_reduced):
    reduced=original-first_discount
    eligible=(reduced if use_reduced else original)>=threshold
    return {"accepted":eligible,"total":reduced-(coupon_discount if eligible else 0)}
cases={"story_16":(10000,2000,7500,1000),"scenario_16":(5000,1500,4000,1000),"story_16_only_threshold_changed":(10000,2000,9000,1000)}
rows={k:{label:coupon(*inputs,mode) for label,mode in [("post_discount",True),("pre_discount",False)]} for k,inputs in cases.items()}
assert rows["story_16"]["post_discount"]==rows["story_16"]["pre_discount"]
assert all(r["post_discount"]!=r["pre_discount"] for k,r in rows.items() if k!="story_16")
Path(__file__).with_name("金额配对复核-12-04.json").write_text(json.dumps(rows,indent=2))
