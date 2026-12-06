import json,subprocess,sys,tempfile
from pathlib import Path
cases=json.loads(sys.argv[1])
assert type(cases) is list and 1<=len(cases)<=8
binary=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else Path(__file__).resolve().with_name('rg')
results=[]
for case in cases:
    assert set(case)=={'ignore','glob'}
    assert all(x is None or type(x) is str and len(x)<=200 and '\n' not in x for x in case.values())
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent if len(sys.argv)==2 else None) as dir_name:
        work=Path(dir_name)
        (work/'.git').mkdir()
        for name in ('a','b','c','other','[abc'):
            (work/name).touch()
        args=[binary,'--no-config','--files']
        if case['ignore'] is not None:
            (work/'.gitignore').write_text(case['ignore']+'\n')
        if case['glob'] is not None:
            args.extend(['-g',case['glob']])
        proc=subprocess.run(args,cwd=work,capture_output=True,text=True,timeout=5)
        results.append(dict(case,exit=proc.returncode,files=sorted(proc.stdout.splitlines())))
print(json.dumps(results))
