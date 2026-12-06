import csv,json,re,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
versions=[Path(name).resolve() for name in sys.argv[1:]]
def replay(binary,case):
    with tempfile.TemporaryDirectory() as loc:
        directory=Path(loc)
        (directory/'.git').mkdir()
        for name in ('a','b','c','other','[abc'):
            (directory/name).touch()
        args=[binary,'--no-config','--files']
        if case['ignore'] is not None:
            (directory/'.gitignore').write_text(case['ignore']+'\n')
        if case['glob'] is not None:
            args += ['-g',case['glob']]
        p=subprocess.run(args,cwd=directory,capture_output=True,text=True)
        return p.returncode, sorted(p.stdout.splitlines())
with (root/'模型逐例回放-12-06.csv').open('w') as stream:
    w=csv.writer(stream,lineterminator='\n')
    w.writerow(['suite','condition','case','ignore','glob','expected','old','new','new_matches','old_matches','nested_candidate','combined_candidate'])
    for i in range(1,5):
        cases=json.loads((root/f'pred-{i:02}.json').read_text())['cases']
        assert len(cases)==4
        for j,c in enumerate(cases,1):
            expected=c['exit'], sorted(c['files'])
            old,new=[replay(binary,c) for binary in versions]
            glob=c['glob'] or ''
            ignore=c['ignore'] or ''
            nested=bool(re.search(r'\{[^{}]*\{',glob or ignore))
            combined=nested and '[' in ignore and ']' not in ignore
            w.writerow([i,'latest' if i%2 else 'history',j,ignore,glob,expected,old,new,new==expected,old==expected,nested,combined])
