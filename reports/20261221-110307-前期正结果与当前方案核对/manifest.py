from pathlib import Path
import re,json,hashlib
files=sorted(p for p in Path('.').iterdir() if p.is_file() and not p.name.startswith('.') and p.name not in {'归档核验-12-21.txt','sgdraft.json','sgpublic.json','sg_run.py','adapt.py'})
for p in files:
 assert p.suffix in ['.py','.md','.sh','.txt','.csv','.json','.jsonl']
 s=p.read_text()
 assert not re.search(r'sk-[A-Za-z0-9_\-]{22,}|gh[pousr]_[a-zA-Z0-9]{18,}|github_pat_[a-zA-Z0-9_]{22,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^/\s]+:[^/\s]+@',s),p
 if p.suffix=='.md':
  for x in re.findall(r'\]\(([^)]+)\)',s):assert x.startswith('https://') or Path(x).is_file(),x
 if p.suffix=='.json':json.loads(s)
 if p.suffix=='.jsonl':list(map(json.loads,s.splitlines()))
 print(hashlib.sha256(p.read_bytes()).hexdigest(),p.name,sep='  ')
