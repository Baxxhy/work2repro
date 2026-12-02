"""Replay with a scoring-side DB read after checkout, outside generation."""
from pathlib import Path
import json,sys,shutil
from pilot import BASE, HELPER, prepare, apply,score,dump
root=Path(sys.argv[1]).resolve()
mode=sys.argv[2]
name=sys.argv[3]
cell=prepare(root/"replays"/mode,name)
repo=cell/"ws/repo"
if mode.startswith("developer"):
    p=BASE/"kits/sylius/1.1/exec/release"
    ref=json.loads((p/"gold"/("41a802d82da3adc9.json" if name.startswith("delete") else "789a5d06e650cd1c.json")).read_text())
    for rel in ref["files"]:
        dest=repo/rel;dest.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p/"gold_tree"/rel,dest)
    (repo/"behat_services.yml").write_text(json.dumps({"services":ref["di_fragment"]}))
else:
    apply(cell,json.loads((root/name/"answer1.json").read_text()))
    if mode in {"only","wire"}:
        from readback_helpers import add_reference
        add_reference(cell,name)
        if mode=="wire":
            import yaml
            cfg=repo/"behat_services.yml"
            data=yaml.safe_load(cfg.read_text())
            context=next(k for k in data["services"] if k.endswith("CouponPurchaseSetupContext"))
            data["services"][context]["arguments"]["$objectManager"]="@sylius.manager.order"
            cfg.write_text(yaml.safe_dump(data))
h=repo/HELPER
if mode=="rescue":
    import subprocess
    h.write_bytes(subprocess.check_output(["tar","--zstd","-xf",str(BASE/"views/sylius/base.tar.zst"),"-O",str(HELPER)]))
s=h.read_text()
if mode in {"developer_without_coupon","candidate_without_coupon"}:
    a=s.index("public function theCustomerBoughtSingleUsing(")
    b=s.index("$order->setPromotionCoupon($coupon);",a)
    s=s[:b]+s[b:].replace("$order->setPromotionCoupon($coupon);","/* evaluator omits coupon association */",1)
a=s.index("public function theCustomerChoseShippingToWithPayment(")
b=s.index("$this->objectManager->flush();",a)+len("$this->objectManager->flush();")
probe="""
        $row=$this->objectManager->getConnection()->fetchAssociative(
            'SELECT o.number, o.state, c.code AS coupon, c.used AS uses_count, (SELECT SUM(i.quantity) FROM sylius_order_item i WHERE i.order_id=o.id) AS quantity FROM sylius_order o LEFT JOIN sylius_promotion_coupon c ON c.id=o.promotion_coupon_id WHERE o.id=?', [$order->getId()]);
        file_put_contents('/r2t-state/coupon-row.json',json_encode($row));
"""
h.write_text(s[:b]+probe+s[b:])
r=score(cell,"verified")
f=Path(json.loads((cell/"setup.json").read_text())["state"])/"coupon-row.json"
dump(cell/"result.json",{"scenario":r,"after_checkout":json.loads(f.read_text()) if f.exists() else None})
