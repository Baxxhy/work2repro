import json,subprocess,sys,re
from pathlib import Path
here=Path(__file__).resolve().parent
app=Path(sys.argv[1])
repo=app/'ws/repo'
folder=repo/'features/shop/promotion/receiving_discount'
cases=json.loads((here/'blind.json').read_text())
records=[]
for flip in (False,True):
    blocks=['@receiving_discount\nFeature: Check promotion priorities']
    for i in range(4):
        choice=json.loads((here/f"choice-{i+1:02}.json").read_text())
        case=cases[0].replace('priced at "$5.00"', f'priced at "${choice["price_dollars"]}.00"')
        setup=case.split('    Background:\n')[1]
        setup=re.sub(r'^    Scenario:.*\n','',setup,flags=re.M)
        if flip:
            setup=setup.replace("with priority 4","with priority 0")
        exp=choice["expected_cents"]/100
        blocks.append(f'    @api\n    Scenario: paired-priority-{i}\n'+setup.replace('<amount1>',f'${exp:.2f}'))
    feature=folder/f'choice130835_{int(flip)}.feature'
    feature.write_text('\n\n'.join(blocks)+'\n')
    try:
        cmd='cd repo && php vendor/bin/behat --suite=api_receiving_discount --format=pretty '+str(feature.relative_to(repo))
        r=subprocess.run([sys.executable,str(app/'run.py'),cmd],capture_output=True,text=True,timeout=600)
        out=r.stdout+r.stderr
        sections=re.split(r'Scenario: paired-priority-(\d+)',out)
        assert len(sections)==9,out[-4000:]
        results=[]
        for k in range(1,len(sections),2):
            raw=sections[k+1].split('--- Failed scenarios:')[0]
            err=[l.strip() for l in raw.splitlines() if 'Expected totals are not the same' in l]
            actual=[json.loads(e.split("Received message:",1)[1].split(" (Webmozart",1)[0])["total"] for e in err]
            results.append(dict(index=int(sections[k]),unexpected_totals=actual))
        summary=[l for l in out.splitlines() if re.match(r'^\d+ (scenarios|steps)',l)]
        records.append(dict(reversed=flip,exit=r.returncode,summary=summary,results=results))
        print(records[-1],flush=True)
        assert ('4 scenarios (3 passed, 1 failed)' if flip else '4 scenarios (3 passed, 1 failed)') in out,out[-2000:]
    finally:
        feature.unlink()
(here/'choice-native.json').write_text(json.dumps(records,indent=2))
