"""Restore a shared syntax failure; no access to either scoring version."""
from pathlib import Path
import sys,ast
root=Path(__file__).resolve().parent
source=root.parent/'20261221-160944-BlindCourt源码检索与复杂见证'
sys.path.insert(0,str(source))
from formal30 import Backend, emit, spec, path, compare, save, read
k='0729-002'
f=path(k)/'common.json'
raw=read(path(k)/'97b6b29d029e6132737c2118bd37b25d808b708e34a24f7a12df59b5eade9409.json')['answer']
try:ast.parse(raw)
except SyntaxError as exc:
    assert exc.lineno==69 and raw.count('∧')==1 and raw.splitlines()[68][exc.offset-1]=='∧'
else:raise AssertionError("wrong input")
fixed=raw.replace(" ∧ "," and ")
ast.parse(fixed)
if not f.exists():
    save(f,dict(code=fixed,events=[dict(prompt='97b6b29d029e6132737c2118bd37b25d808b708e34a24f7a12df59b5eade9409',syntax_normalization='U+2227 to and')]))
assert read(f)['code']==fixed
if __name__=='__main__' and not (path(k)/'formal.grade').exists():compare(k)
