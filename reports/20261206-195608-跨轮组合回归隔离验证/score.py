import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root=Path(__file__).resolve().parent
source,=root.parent.glob('20261206-195030*')
normal, mutant, official=(Path(x).resolve() for x in sys.argv[1:])
files=['[abc','a','b','c','other']
def run(binary, ignore=None, glob=None):
    with tempfile.TemporaryDirectory() as dirname:
        directory=Path(dirname)
        (directory/'.git').mkdir()
        for name in files:
            (directory/name).touch()
        args=[binary,'--no-config','--files']
        if ignore is not None:
            (directory/'.gitignore').write_text(ignore+'\n')
        if glob is not None:
            args += ['-g',glob]
        got=subprocess.run(args,cwd=directory,capture_output=True,text=True,timeout=5)
        return got.returncode,sorted(got.stdout.splitlines())

controls=[
    ('nested_glob',None,'{a,{b,c}}',(0,['a','b','c'])),
    ('strict_cli',None,'[abc',(2,[])),
    ('literal_ignore','[abc',None,(0,['a','b','c','other'])),
    ('single_level_ignore','{[abc,a}',None,(0,['b','c','other'])),
    ('nested_closed_ignore','{a,{b,c}}',None,(0,['[abc','other'])),
    ('combined_ignore','{a,{b,[abc}}',None,(0,['c','other'])),
    ('combined_other_branch','{{a,[abc},b}',None,(0,['c','other'])),
]
with (root/'原生变体校准-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['case','ignore','glob','expected','normal','mutant','official'])
    for idx,(name,ignore,glob,expected) in enumerate(controls):
        orig,changed,published=(run(exe,ignore,glob) for exe in (normal,mutant,official))
        assert orig==published==expected,(name,orig,published,expected)
        assert (orig!=changed)==(idx>=5),(name,orig,changed)
        w.writerow([name,ignore,glob,expected,orig,changed,published])

with (root/'模型套件与隔离变体-12-06.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['batch','condition','suite','case','ignore','glob','expected','normal','mutant','normal_pass','mutant_pass'])
    for batch,folder in [('prior',source),('new',root)]:
        for i in range(1,5):
            cases=json.loads((folder/f'pred-{i:02}.json').read_text())['cases']
            assert len(cases)==4
            for j,c in enumerate(cases,1):
                expected=c['exit'],sorted(c['files'])
                before,after,published=(run(x,c['ignore'],c['glob']) for x in (normal,mutant,official))
                assert before==published,(i,j,before,published)
                labels=('latest','history') if batch=='prior' else ('history','checklist')
                w.writerow([batch,labels[(i-1)%2],i,j,c['ignore'],c['glob'],expected,before,after,before==expected,after==expected])
