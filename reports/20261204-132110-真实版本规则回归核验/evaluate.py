import sys,json,tempfile,subprocess,os,csv
from pathlib import Path
d=Path(__file__).resolve().parent
if sys.argv[1]=='child':
    from packaging.specifiers import Specifier,SpecifierSet
    result=[]
    for c in json.load(sys.stdin):
        try:
            rule=(SpecifierSet(c['left']) & SpecifierSet(c['right'])) if 'left' in c else Specifier(c['spec'])
            result.append(rule.contains(c['candidate']))
        except ValueError as e:result.append(type(e).__name__)
    print(json.dumps(result))
    sys.exit()
root=Path(sys.argv[1])
pairs=[(493,'5984e3b','e99b37e'),(561,'3223f8c','cb21fc7'),(712,'cc0c65c','c52d2b3')]
rows=[]
for i in range(9):
    n,a,b=pairs[i%3]
    cases=json.loads((d/f'pred-{i+1:02}.json').read_text())['cases']
    assert all(type(c['expected']) is bool for c in cases)
    outputs=[]
    for rev in (a,b):
        lib=next(root.glob('packaging-'+rev+'*'))
        if (lib/'src/packaging').is_dir():lib=lib/'src'
        env=dict(os.environ,PYTHONPATH=str(lib),PYTHONHASHSEED='123',PYTHONDONTWRITEBYTECODE='1')
        r=subprocess.run([sys.executable,str(d/'evaluate.py'),'child'],input=json.dumps(cases),text=True,capture_output=True,env=env,check=True)
        outputs.append(json.loads(r.stdout))
    expect=[c['expected'] for c in cases]
    print(i+1,n,len(cases),outputs[1]==expect,outputs[0]!=outputs[1],sum(x!=y for x,y in zip(*outputs)))
    for j,c in enumerate(cases):rows.append(dict(pr=n,suite=i+1,index=j+1,case=json.dumps(c),before=outputs[0][j],after=outputs[1][j],expected=c['expected']))
with (d/'逐例历史回放-12-04.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
