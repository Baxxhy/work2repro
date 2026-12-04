"""Verify the four fixed expectations against the unmodified Sylius API."""
from pathlib import Path
import hashlib,json,re,shutil,sys,tarfile,tempfile,subprocess
from req2test import packs
base,previous=map(lambda s:Path(s).resolve(),sys.argv[1:])
root=Path(__file__).resolve().parent
ws=previous/'native-workspace'
repo=ws/'repo'
source='src/Sylius/Component/Core/Shipping/Checker/Rule/OrderTotalGreaterThanOrEqualRuleChecker.php'
with tarfile.open(base/'upstream.tgz') as t:
    upstream=t.extractfile(next(n for n in t.getnames() if n.endswith('/'+source))).read()
assert (repo/source).read_bytes()==upstream
folder=repo/'features/shop/shipping/applying_shipping_method_rules'
original=folder/'seeing_estimated_shipping_cost_based_on_items_total.feature'
steps=[original.read_text().split('    @api')[0]]
for i,(cheap,exp,fee) in enumerate([(1,0,10),(0,1,1),(1,1,1),(1,2,1)]):
    steps+=['    @api',f'    Scenario: fee-unit-check-{i}']
    for product,qty in [('Cheap Jacket',cheap),('Expensive Jacket',exp)]:
        steps.extend([f'        Given I added product "{product}" to the cart']*qty)
    steps+=['        When I check the details of my cart',f'        Then my cart estimated shipping cost should be "${fee}.00"','']
feature=folder/'fee_probe_143746.feature'
setup=json.loads((base/'setup.json').read_text())
for bind in setup['binds']:
    for path,replacement in [(base/'ws',ws),(base/'ws/repo',repo),(base/'ws.rt',previous/'native-state')]:
        if bind['source']==str(path):
            bind['source']=str(replacement)
cmd='cd repo && php vendor/bin/behat --suite=api_applying_shipping_method_rules --format=pretty --no-colors '+str(feature.relative_to(repo))
args=packs._preflight_argv(setup,cmd)
at=args.index('--chdir')
fixture=Path('/root/Baxxhy/work2/reproductions/coupon-20261203/delete_fixture')
for script,target in [('mysql-service.sh','services'),('isolated-run.sh','run')]:
    args[at:at]=['--ro-bind',str(fixture/script),'/r2t-rt/libexec/'+target]
with tempfile.TemporaryDirectory(dir=root) as tmp:
    shutil.copytree('/root/lby-docker/req2test/user/benchmark/runtime-packs/sylius/state-template/mysql',tmp,dirs_exist_ok=True)
    args[at:at]=['--bind',tmp,'/r2t-state/mysql']
    with feature.open('x') as f:
        f.write('\n'.join(steps))
    try:
        r=subprocess.run(args,text=True,capture_output=True,timeout=600)
        count=re.search(r'^(\d+) scenarios \((\d+) passed\)',r.stdout,re.M)
        assert r.returncode==0 and count and count.groups()==('4','4')
        print(json.dumps(dict(scenarios=4,passed=4,fee_cents=[1000,100,100,100],checker_sha256=hashlib.sha256(upstream).hexdigest())))
    finally:
        feature.unlink()
