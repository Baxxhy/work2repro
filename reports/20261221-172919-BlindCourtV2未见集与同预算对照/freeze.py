from pathlib import Path
import subprocess,sys,json,hashlib
D=Path(__file__).resolve().parent
subprocess.run([sys.executable,'verify_results.py'],cwd=D,check=True)
passed=json.loads((D/'mechanism.json').read_text())['passed']
name='冻结清单-12-21.txt' if passed else '开发快照-12-21.txt'
files=[]
for p in sorted(D.rglob('*')):
    rel=p.relative_to(D)
    if any(i.startswith('.') or i=='__pycache__' for i in rel.parts):continue
    if not p.is_file():continue
    if p.suffix in ('.py','.sh') or p.name in ('cohort.json','repositories.json','excluded_dev_tasks.json','historical_pool.json','smoke_ids.json','mechanism.json','imports.json','requirements.txt'):
        files.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(rel))
out=D/name
if out.exists():assert out.read_text()=='\n'.join(files)+'\n'
else:out.write_text('\n'.join(files)+'\n')
print(name,len(files))
