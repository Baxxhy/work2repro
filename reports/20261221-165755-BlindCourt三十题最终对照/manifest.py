"""List public artifacts only. Omit local sandboxes, generated source, patches and model transcripts."""
import re,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
for p in sorted(root.rglob('*')):
    rel=p.relative_to(root)
    if any(x.startswith('.') or x=='__pycache__' for x in rel.parts):continue
    if not p.is_file() or p.name=='归档核验-12-21.txt':continue
    if len(rel.parts)>1 and rel.parts[0] not in ('contest_source','src','second_source'):continue
    assert not p.is_symlink()
    assert p.suffix in {'.py','.sh','.md','.json','.txt','.csv'},rel
    s=p.read_text()
    assert not re.search(r'sk-[A-Za-z0-9_\-]{22,}|gh[pousr]_[a-zA-Z0-9]{18,}|github_pat_[a-zA-Z0-9_]{22,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-',s),rel
    if p.suffix=='.json':json.loads(s)
    if p.suffix=='.md':
        for link in re.findall(r'\]\(([^)]+)\)',s):
            assert link.startswith('https://') or (p.parent/link).is_file(),link
    print(hashlib.sha256(p.read_bytes()).hexdigest(),rel,sep='  ')
