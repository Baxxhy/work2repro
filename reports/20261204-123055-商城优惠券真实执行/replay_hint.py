from pathlib import Path
import json,subprocess,sys
root=Path(__file__).resolve().parent
repo=root/"ws/repo"
folder=repo/"features/shop/promotion/applying_promotion_coupon"
source=(folder/"applying_coupon_on_already_discounted_cart.feature").read_text()
head=source.split("    @api @ui")[0]
scenario=source.split("    @api @ui")[1]
rows={k:dict(price=100,minimum=m,total=t,discount=100-t) for k,m,t in [("translated",75,70),("threshold_only",90,80)]}
rows.update({k.stem:json.loads(k.read_text()) for k in sorted(root.glob("hint-*.json"))})
assert len(rows)==8
body="@applying_promotion_coupon\nFeature: Coupon after product discount\n"
for name,x in rows.items():
    steps=head.split("    Background:")[1].strip().replace("$50.00",f"${x['price']}.00").replace('this promotion gives "$15.00" discount to every order','this promotion gives "20%" off on a "PHP T-Shirt" product').replace("$40.00",f"${x['minimum']}.00")
    actions=scenario.split("\n",2)[2].split("        And my discount should")[0].replace("$35.00",f"${x['total']}.00")
    body+=f"\n    @api\n    Scenario: {name}\n        "+steps+"\n"+actions.strip("\n")+"\n"
feature=folder/"hint_amounts.feature"
feature.write_text(body)
checker=repo/"src/Sylius/Component/Core/Promotion/Checker/Rule/ItemTotalRuleChecker.php"
observer=repo/"src/Sylius/Behat/Context/Api/Shop/CartContext.php"
original,context=checker.read_text(),observer.read_text()
needle="$promotionSubjectTotal = $subject->getPromotionSubjectTotal();"
tag="        Assert::same($total, (int) $responseTotal, 'Expected totals are not the same."
assert original.count(needle)==1 and context.count(tag)==1
recs=[]
try:
    observer.write_text(context.replace(tag,"        file_put_contents('/var/www/html/amount-observed.txt', (string) $responseTotal . PHP_EOL, FILE_APPEND);\n"+tag))
    for mode in ["reference","gross"]:
        checker.write_text(original.replace(needle,"$promotionSubjectTotal = array_sum(array_map(static fn ($item) => $item->getUnitPrice() * $item->getQuantity(), $subject->getItems()->toArray()));" if mode=="gross" else needle))
        observed=repo/"amount-observed.txt"
        observed.write_text("")
        cmd="cd repo && php vendor/bin/behat --suite=api_applying_promotion_coupon --format=progress "+str(feature.relative_to(repo))
        r=subprocess.run([sys.executable,str(root/"run.py"),cmd],capture_output=True,text=True,timeout=650)
        (root/(mode+"-hint.log")).write_text(r.stdout+r.stderr)
        vals=[int(line) for line in observed.read_text().splitlines()]
        assert len(vals)==len(rows),(mode,vals,r.stdout[-1200:])
        failed=0
        for (name,x),actual in zip(rows.items(),vals):
            passed=actual==100*x["total"]
            assert x["discount"]+x["total"]==x["price"]
            recs.append(dict(mode=mode,name=name,**x,actual_cents=actual,passed=passed))
            failed+=not passed
        assert "8 scenarios" in r.stdout and ((failed == 0 and r.returncode == 0) or (failed > 0 and f"{failed} failed" in r.stdout))
        print(mode,failed,flush=True)
finally:
    checker.write_text(original)
    observer.write_text(context)
(root/"hint-execution.json").write_text(json.dumps(recs,indent=2))
