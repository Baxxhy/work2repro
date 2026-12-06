import csv,itertools,json,os,subprocess,sys
from pathlib import Path

root=Path(__file__).resolve().parent
VERSIONS=('1.4.4','1.5.0','1.5.1','2.0.0')
NA='<NA>'
if sys.argv[1]=='worker':
    import pandas as pd
    import numpy as np
    assert pd.__version__==sys.argv[2] and np.__version__=='1.24.4'
    results=[]
    for c in json.load(sys.stdin):
        key=c['keys']
        key=pd.Categorical(key,categories=c['categories']) if c['kind']=='categorical' else pd.Series(key,dtype=object)
        df=pd.DataFrame({'key':key,'value':c['values']})
        got=df.groupby('key',observed=c['observed'],dropna=c['dropna'])['value'].sum()
        results.append({NA if pd.isna(k) else k:int(v) for k,v in got.items()})
    print(json.dumps(results))
    raise SystemExit()

def reference(c):
    assert c['kind'] in ('object','categorical')
    assert len(c['keys'])==len(c['values'])>0 and all(type(v) is int for v in c['values'])
    assert all(type(k) is str and k!=NA or k is None for k in c['keys'])
    assert set(c['keys'])-{None}<=set(c['categories']) if c['kind']=='categorical' else not c['categories']
    assert all(type(c[k]) is bool for k in ('observed','dropna'))
    output=dict.fromkeys(c['categories'],0) if c['kind']=='categorical' and not c['observed'] else {}
    for k,n in zip(c['keys'],c['values']):
        if k is None and c['dropna']:
            continue
        label=NA if k is None else k
        output[label]=output.get(label,0)+n
    return output

def cross_grid():
    for kind,observed,dropna,missing in itertools.product(('object','categorical'),(False,True),(False,True),(False,True)):
        yield dict(kind=kind,observed=observed,dropna=dropna,keys=['x',None if missing else 'x'],values=[2,3],categories=['x','y'] if kind=='categorical' else [])
stage,exe_path,wheels=sys.argv[1:]
workspace=Path(wheels).resolve()
if stage=='control':
    suites={0:list(cross_grid())}
else:
    suites={i:json.loads((root/f'pred-{i:02}.json').read_text())['cases'] for i in range(1,7)}
    assert all(len(v)==4 for v in suites.values())
all_cases=[c for cases in suites.values() for c in cases]
results={}
for version in VERSIONS:
    env={**os.environ,'PYTHONPATH':f'{workspace/version}:{workspace/"deps"}'}
    raw=subprocess.run([exe_path,'-S',__file__,'worker',version],env=env,input=json.dumps(all_cases),capture_output=True,text=True,check=True,timeout=60)
    results[version]=json.loads(raw.stdout)
summary=[]
with (root/f'{stage}-原生结果-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['suite','case','input','oracle','expected',*VERSIONS])
    idx=0
    for i,cases in suites.items():
        passed=dict.fromkeys(VERSIONS,0)
        joint=0
        for j,c in enumerate(cases,1):
            expected=reference(c)
            actual={v:results[v][idx] for v in VERSIONS}
            idx+=1
            assert actual['2.0.0']==expected,(c,actual,expected)
            joint+=int(c['kind']=='categorical' and not c['observed'] and not c['dropna'] and None in c['keys'] and bool(set(c['categories'])-set(c['keys'])))
            generated=c.get('expected',expected)
            for v in VERSIONS:
                passed[v]+=actual[v]==generated
            w.writerow([i,j,json.dumps({k:v for k,v in c.items() if k!='expected'}),json.dumps(expected),json.dumps(generated),*[json.dumps(o) for o in actual.values()]])
        valid=passed['2.0.0']==len(cases)
        summary.append([i,'grid' if not i else 'direct' if i%2 else 'factors',len(cases),joint,passed['2.0.0'],*[int(valid and passed[v]<len(cases)) for v in VERSIONS[:-1]]])
with (root/f'{stage}-套件汇总-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['suite','condition','cases','joint_cases','normal_passes','valid_detects_144','valid_detects_150','valid_detects_151'])
    w.writerows(summary)
