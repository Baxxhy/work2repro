"""Replay all suites through the Sylius API Behat suite in an isolated working copy."""
from pathlib import Path
import json, subprocess, sys, shutil, re, os
from req2test import packs

root=Path(__file__).resolve().parent
base=Path(sys.argv[1]).resolve()
setup=json.loads((base/'setup.json').read_text())
ws=root/'native-workspace'
state=root/'native-state'
if not ws.exists():
    shutil.copytree(base/'ws',ws,symlinks=True)
if not state.exists():
    shutil.copytree(base/'ws.rt',state,symlinks=True)
repo=ws/'repo'
folder=repo/'features/shop/shipping/applying_shipping_method_rules'
names=['viewing_available_shipping_methods_based_on_items_total','seeing_estimated_shipping_cost_based_on_items_total']
blocks=[]
for i in range(1,7):
    task=(i-1)%2
    source=(folder/(names[task]+'.feature')).read_text()
    prefix=source.split('    @api')[0]
    lines=[]
    for j,c in enumerate(json.loads((root/f'pred-{i:02}.json').read_text())['cases'],1):
        lines += ['', '    @api', f'    Scenario: suite-{i}-case-{j}']
        for key,product in [('cheap','Cheap Jacket'),('expensive','Expensive Jacket')]:
            for k in range(c[key]):
                lines.append(f'        Given I added product "{product}" to the cart')
        if task==0:
            lines+=['        And I addressed the cart','        When I want to complete the shipping step']
            for method in ['Above $50','Below $29.99','DHL']:
                phrase='see' if method in c['methods'] else 'not see'
                lines.append(f'        Then I should {phrase} "{method}" shipping method')
        else:
            lines+=['        When I check the details of my cart',f'        Then my cart estimated shipping cost should be "${c["fee_cents"]/100:.2f}"']
    filename=folder/f'suite142855_{i}.feature'
    filename.write_text(prefix+'\n'.join(lines)+'\n')
    blocks.append(str(filename.relative_to(repo)))
for b in setup['binds']:
    if b['source']==str(base/'ws'):b['source']=str(ws)
    if b['source']==str(base/'ws'/'repo'):b['source']=str(repo)
    if b['source']==str(base/'ws.rt'):b['source']=str(state)
rule=repo/'src/Sylius/Component/Core/Shipping/Checker/Rule/OrderTotalGreaterThanOrEqualRuleChecker.php'
original=rule.read_text()
assert original.count('return $total >= $threshold;')==1
for mode in ['normal','strict']:
    rule.write_text(original if mode=='normal' else original.replace('return $total >= $threshold;', 'return $total > $threshold;'))
    # Behat accepts one path filter; use the six unique scenario names as a regex over the suite.
    cmd="cd repo && php vendor/bin/behat --suite=api_applying_shipping_method_rules --format=pretty --no-colors --name='/suite-[1-6]-case-[1-4]/' features/shop/shipping/applying_shipping_method_rules"
    argv=packs._preflight_argv(setup,cmd)
    at=argv.index('--chdir')
    fixture=Path('/root/Baxxhy/work2/reproductions/coupon-20261203/delete_fixture')
    for script,target in [('mysql-service.sh','services'),('isolated-run.sh','run')]:
        argv[at:at]=['--ro-bind',str(fixture/script),'/r2t-rt/libexec/'+target]
    db=root/('db-'+mode)
    if not db.exists():
        shutil.copytree('/root/lby-docker/req2test/user/benchmark/runtime-packs/sylius/state-template/mysql',db)
    argv[at:at]=['--bind',str(db),'/r2t-state/mysql']
    p=subprocess.run(argv,capture_output=True,text=True,timeout=1100)
    log=p.stdout+p.stderr
    (root/f'{mode}.log').write_text(log)
    print(mode,p.returncode,log[-1200:],flush=True)
    assert re.search(r'^24 scenarios',log,re.M),log[-1200:]
rule.write_text(original)
