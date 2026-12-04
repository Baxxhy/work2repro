from pathlib import Path
import os,sys,subprocess,json
d=Path(__file__).resolve().parent
out=[]
for prefix in ['5984e3b','e99b37e']:
    lib=next(Path(sys.argv[1]).glob('packaging-'+prefix+'*'))
    for seed in [1,2,3,123]:
        for reverse in [False,True]:
            left,right=('~=1.18','~=1.18.0') if reverse else ('~=1.18.0','~=1.18')
            cases=[dict(left=left,right=right,candidate=v) for v in ['1.18.0','1.19.5']]
            env=dict(os.environ,PYTHONPATH=str(lib),PYTHONHASHSEED=str(seed))
            r=subprocess.run([sys.executable,str(d/'evaluate.py'),'child'],input=json.dumps(cases),env=env,capture_output=True,text=True,check=True)
            out.append(dict(version=prefix,seed=seed,left=left,right=right,results=json.loads(r.stdout)))
(d/'operand-order.json').write_text(json.dumps(out,indent=2))
for r in out:print(r)
