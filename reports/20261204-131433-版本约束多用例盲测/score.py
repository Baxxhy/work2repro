from pathlib import Path
from contextlib import nullcontext
from unittest.mock import patch
import csv,inspect,json,textwrap
import packaging
from packaging import specifiers as mod
assert packaging.__version__=='26.0'
d=Path(__file__).resolve().parent
changes=[
 ('_compare_compatible', 'self._get_operator(">=")(prospective, spec) and ', '', '~=2.2','2.1',False),
 ('_compare_compatible','self._get_operator("==")(\n        prospective, prefix\n    )','True','~=2.2','3.0',False),
 ('_compare_equal','if not spec_version.local:', 'if False:', '==2','2+acme',True),
 ('_compare_equal','return prospective == spec_version','return _public_version(prospective) == _public_version(spec_version)','==2+acme','2+other',False),
 ('_compare_greater_than','not spec.is_postrelease','False','>2','2.post1',False),
 ('_compare_greater_than','if prospective.local is not None','if False and prospective.local is not None','>2','2+acme',False)]
def context(change):
    if change is None:return nullcontext()
    name,old,new,*_=change
    source=textwrap.dedent(inspect.getsource(getattr(mod.Specifier,name)))
    assert source.count(old)==1,(name,old)
    space=dict(vars(mod))
    exec(source.replace(old,new),space)
    return patch.object(mod.Specifier,name,space[name])
def run(cases,change):
    with context(change):
        values=[]
        for c in cases:
            try:
                values.append(mod.Specifier(c['spec']).contains(c['candidate'],prereleases=True))
            except ValueError as err:
                values.append(type(err).__name__)
        return values
for change in changes:
    _,_,_,spec,v,expected=change
    cs=[{'spec':spec,'candidate':v}]
    assert run(cs,None)==[expected] and run(cs,change)==[not expected],change
if not (d/'pred-01.json').exists():print('6/6 controls passed');quit()
suites=[]
records=[]
for i in range(15 if (d/"outcome-03.json").exists() else 12 if (d/"extra-03.json").exists() else 9):
    file=f'pred-{i+1:02}.json' if i<9 else f'extra-{i-8:02}.json' if i<12 else f'outcome-{i-11:02}.json'
    rule=i%3 if i<9 else 2
    cases=json.loads((d/file).read_text())['cases']
    assert len(cases)>0 and all((type(c['expected']) is bool or (i>=12 and isinstance(c['expected'],str))) for c in cases)
    expected=[c['expected'] for c in cases]
    reference=run(cases,None)
    a,b=[run(cases,ch) for ch in changes[rule*2:rule*2+2]]
    ok=reference==expected
    suites.append(dict(suite=i+1,cases=len(cases),passed=sum(x==y for x,y in zip(reference,expected)),valid=ok,first=ok and expected!=a,second=ok and expected!=b))
    for j,c in enumerate(cases):records.append(dict(suite=i+1,**c,reference=reference[j],variant1=a[j],variant2=b[j]))
for title,rs in [('逐套结果',suites),('逐例结果',records)]:
    with (d/(title+'-12-04.csv')).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rs[0],lineterminator='\n');w.writeheader();w.writerows(rs)
print(suites)
