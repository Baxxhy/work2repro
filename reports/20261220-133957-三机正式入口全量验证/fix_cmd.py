from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_cmd725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
for n,h in m['files'].items():
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='    destination.write_text(text.replace(old, replacement), encoding="utf-8")'
 assert s.count(a)==1
 s=s.replace(a,'''    # python -c exposes only the target argv to the program.
    cmd_marker = "        elif opts.cmd:"
    if text.count(cmd_marker) != 1:
        raise ValueError("Unsupported command launcher")
    text = text.replace(cmd_marker, cmd_marker + '\\n            sys.argv = ["-c", *opts.arguments]\\n            sys.path[0] = ""')
'''+a)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('cmd_ids.txt').write_text('pylint-dev__pylint-7114\n')
print(sha(mp))
