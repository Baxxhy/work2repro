import json
import re
import subprocess
import sys
from pathlib import Path

here=Path(__file__).resolve().parent
app=Path(sys.argv[1]).resolve()
repo=app/"ws/repo"
folder=repo/"features/shop/promotion/applying_promotion_coupon"
upstream=(folder/"applying_coupon_on_already_discounted_cart.feature").read_text()
head=upstream.split("    @api @ui")[0].split("    Background:")[1].strip()
action=upstream.split("    @api @ui")[1].split("\n",2)[2].split("        And my discount should")[0]
rows=[]
for cond in ("single","stack"):
    for i in range(1,4):
        for j,x in enumerate(json.loads((here/f"{cond}-{i}.json").read_text())["cases"],1):
            assert x['price']>=20 and x['price']%5==0 and x['minimum']>0
            rows.append(dict(cond=cond,suite=i,n=j,**x))
for c,ms in [("single",[100,110]),("stack",[80,90,110])]:
    for j,m in enumerate(ms,1):
        value=80 if c=="stack" else 100
        rows.append(dict(cond=c,suite=0,n=j,price=100,minimum=m,total=value-10 if value>=m else value))

feature=folder/"equal_budget_125050.feature"
parts=["@applying_promotion_coupon\nFeature: Black box threshold scenarios"]
for x in rows:
    setup=head.replace("$50.00",f"${x['price']}.00").replace("$40.00",f"${x['minimum']}.00")
    if x["cond"]=="stack":
        setup=setup.replace('this promotion gives "$15.00" discount to every order','this promotion gives "20%" off on a "PHP T-Shirt" product')
    else:
        setup="\n".join(l for l in setup.splitlines() if 'Automatic sale' not in l and '$15.00' not in l)
    check=action.strip("\n").replace('$35.00',f"${x['total']}.00")
    parts.append(f"    @api\n    Scenario: {x['cond']}-{x['suite']}-{x['n']}\n        "+setup+"\n"+check)
feature.write_text("\n\n".join(parts)+"\n")

checker=repo/"src/Sylius/Component/Core/Promotion/Checker/Rule/ItemTotalRuleChecker.php"
observer=repo/"src/Sylius/Behat/Context/Api/Shop/CartContext.php"
source,obs=checker.read_text(),observer.read_text()
subject="$promotionSubjectTotal = $subject->getPromotionSubjectTotal();"
match="return $this->getComparisonOperatorMatcher()->match($promotionSubjectTotal, $amount, $comparisonOperator);"
tag="        Assert::same($total, (int) $responseTotal, 'Expected totals are not the same."
assert source.count(subject)==source.count(match)==obs.count(tag)==1
edits={"reference":source,"strict":source.replace(match,"return $promotionSubjectTotal > $amount;"),
       "always":source.replace(match,"return true;"),"gross":source.replace(subject,"$promotionSubjectTotal = array_sum(array_map(static fn ($item) => $item->getUnitPrice() * $item->getQuantity(), $subject->getItems()->toArray()));")}
runs=[]
try:
    observer.write_text(obs.replace(tag,"        file_put_contents('/var/www/html/observed-125050.txt', (string) $responseTotal . PHP_EOL, FILE_APPEND);\n"+tag))
    for mode,body in edits.items():
        checker.write_text(body)
        seen=repo/"observed-125050.txt"
        seen.write_text("")
        r=subprocess.run([sys.executable,str(app/"run.py"),"cd repo && php vendor/bin/behat --suite=api_applying_promotion_coupon --format=progress "+str(feature.relative_to(repo))],capture_output=True,text=True,timeout=600)
        out=r.stdout+r.stderr
        (here/f"{mode}-summary.txt").write_text("\n".join(l for l in out.splitlines() if "Scenario:" in l or re.match(r"^\d+ (scenarios|steps)",l))+"\n")
        actuals=list(map(int,seen.read_text().splitlines()))
        assert len(actuals)==len(rows) and "23 scenarios" in out,out[-800:]
        failures=0
        for x,actual in zip(rows,actuals):
            value=x["price"]*(80 if x["cond"]=="stack" else 100)
            cutoff=100*x["minimum"]
            qualifies={"reference":value>=cutoff,"strict":value>cutoff,"always":True,"gross":x["price"]*100>=cutoff}[mode]
            assert actual==value-1000*qualifies,(x,actual)
            ok=actual==x["total"]*100
            failures+=not ok
            runs.append(dict(**x,mode=mode,actual_cents=actual,passed=ok))
        assert (failures==0 and r.returncode==0) or (r.returncode==1 and f"{failures} failed" in out)
        print(mode,len(rows),failures,flush=True)
finally:
    checker.write_text(source)
    observer.write_text(obs)
(here/"execution.json").write_text(json.dumps(runs,indent=2))
