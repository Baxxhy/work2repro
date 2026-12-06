import csv,itertools,json,os,re,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent

if sys.argv[1]=='worker':
    from packaging.specifiers import Specifier
    print(json.dumps([Specifier(c['spec']).contains(c['candidate']) for c in json.load(sys.stdin)]))
    raise SystemExit()

def split(version):
    assert re.fullmatch(r'(?:\d+!)?\d+(?:\.\d+)*',version),version
    epoch,sep,release=version.partition('!')
    return (int(epoch),[int(n) for n in release.split('.')]) if sep else (0,[int(n) for n in epoch.split('.')])
def reference(case):
    spec=case['spec']
    assert spec.startswith('==') and spec.endswith('.*')
    ep,a=split(spec[2:-2])
    eq,b=split(case['candidate'])
    return ep==eq and a==(b+[0]*len(a))[:len(a)]
def grid():
    for ep,short,identical,same_epoch in itertools.product((0,2),(False,True),(False,True),(False,True)):
        cp=ep if same_epoch else (2 if ep==0 else 0)
        prefix='1.0.0.0'
        cand=('1' if identical else '9')+('.0' if short else '.0.0.0')
        form=lambda e,v: f'{e}!{v}' if e else v
        yield dict(spec='=='+form(ep,prefix)+'.*',candidate=form(cp,cand))
    yield dict(spec='==0!2.*',candidate='2')
    yield dict(spec='==1.02.*',candidate='1.2.9')
stage,history=sys.argv[1:]
history=Path(history).resolve()
suites={0:list(grid())} if stage=='control' else {i:json.loads((root/f'pred-{i:02}.json').read_text())['cases'] for i in range(1,7)}
variants={'before561':'3223f8c','after561':'cb21fc7','before712':'cc0c65c','after712':'c52d2b3'}
flat=sum(suites.values(),[])
observations={}
for key,rev in variants.items():
    package,=history.glob('packaging-'+rev+'*')
    src=package/'src' if (package/'src'/'packaging').is_dir() else package
    env={**os.environ,'PYTHONPATH':str(src),'PYTHONDONTWRITEBYTECODE':'1'}
    result=subprocess.check_output([sys.executable,'-S',__file__,'worker'],cwd='/tmp',env=env,input=json.dumps(flat),text=True,timeout=20)
    observations[key]=json.loads(result)
with (root/f'{stage}-版本原生回放-12-06.csv').open('w') as f, (root/f'{stage}-版本套件结果-12-06.csv').open('w') as g:
    w,b=(csv.writer(stream,lineterminator='\n') for stream in (f,g))
    w.writerow(['suite','case','spec','candidate','expected','oracle',*variants])
    b.writerow(['suite','condition','cases','repair_matches','valid_rejects_before712','valid_preserves_561'])
    offset=0
    for i,cases in suites.items():
        valid=detect=False
        hits=0
        preserved=0
        for j,c in enumerate(cases,1):
            oracle=reference(c)
            expected=c.get('expected',oracle)
            assert type(expected) is bool
            actual={v:values[offset] for v,values in observations.items()}
            offset+=1
            assert actual['after712']==oracle,(c,actual,oracle)
            hits+=actual['after712']==expected
            detect|=actual['before712']!=expected
            preserved+=actual['before561']!=oracle and actual['after561']==actual['after712']==expected
            w.writerow([i,j,c['spec'],c['candidate'],expected,oracle,*actual.values()])
        valid=hits==len(cases)
        b.writerow([i,'control' if not i else 'direct' if i%2 else 'factors',len(cases),hits,int(valid and detect),int(valid and preserved>0)])
