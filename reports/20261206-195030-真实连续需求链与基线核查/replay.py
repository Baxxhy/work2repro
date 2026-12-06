"""Use only public CLI behavior and independently fixed expected file sets."""
import csv,subprocess,sys,tempfile
from pathlib import Path
versions=tuple(Path(p).resolve() for p in sys.argv[1:])
checks=[
    ('nested_override',None,['--files','-g','{a,{b,c}}'],(0,('a','b','c'))),
    ('ignore_unclosed','[abc',['--files'],(0,('a','b','c','other'))),
    ('override_unclosed',None,['--files','-g','[abc'],(2,())),
    ('ignore_combined','{[abc,{a,b}}',['--files'],(0,('c','other'))),
]
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['version','case','exit','files','matches_new_requirement'])
for binary in versions:
    version=subprocess.check_output([binary,'--version'],text=True).splitlines()[0]
    for name,pattern,args,expected in checks:
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'.git').mkdir()
            for filename in ('a','b','c','other','[abc'):
                (p/filename).touch()
            if pattern is not None:
                (p/'.gitignore').write_text(pattern+'\n')
            r=subprocess.run([binary,'--no-config',*args],cwd=p,capture_output=True,text=True,check=False)
            got=(r.returncode,tuple(sorted(r.stdout.splitlines())))
            w.writerow([version,name,*got,got==expected])
