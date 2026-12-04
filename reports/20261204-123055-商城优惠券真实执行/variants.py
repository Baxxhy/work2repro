from pathlib import Path
import subprocess,sys,json
root=Path(__file__).resolve().parent
repo=root/"ws/repo"
feature=Path("features/shop/promotion/applying_promotion_coupon/applying_coupon_on_already_discounted_cart.feature")
checker=repo/"src/Sylius/Component/Core/Promotion/Checker/Rule/ItemTotalRuleChecker.php"
original=checker.read_text()
text=(repo/feature).read_text()
feature_template=text.split("    @api @ui")[0]
featpaths=[]
for case,threshold,total,discount in [("model75",75,70,30),("cross90",90,80,20)]:
    header=feature_template.replace("$50.00","$100.00").replace('this promotion gives "$15.00" discount to every order','this promotion gives "20%" off on a "PHP T-Shirt" product').replace("$40.00",f"${threshold}.00")
    scenario=text.split("    @api @ui")[1].replace('Not applying the coupon when another promotion reduced the cart below the threshold',case).replace("$35.00",f"${total}.00").replace("-$15.00",f"-${discount}.00")
    path=feature.parent/(case+".feature")
    (repo/path).write_text(header+"    @api @ui"+scenario)
    featpaths.append(path)
testsrc="$promotionSubjectTotal = $subject->getPromotionSubjectTotal();"
assert original.count(testsrc)==1
seen={}
try:
    for version in ["reference","wrong"]:
        body=original.replace(testsrc,"$promotionSubjectTotal = $subject->getItemsSubtotal();" if version=="wrong" else testsrc)
        checker.write_text(body)
        for filename in [feature,*featpaths]:
            command="cd repo && php vendor/bin/behat --suite=api_applying_promotion_coupon --format=progress "+str(filename)
            r=subprocess.run([sys.executable,str(root/"run.py"),command],capture_output=True,text=True,timeout=650)
            key=version+"-"+filename.stem
            seen[key]=r.returncode
            (root/(key+".log")).write_text(r.stdout+r.stderr)
            print(key,r.returncode,(r.stdout+r.stderr)[-450:],flush=True)
finally:
    checker.write_text(original)
(root/"outcomes.json").write_text(json.dumps(seen,indent=2))
