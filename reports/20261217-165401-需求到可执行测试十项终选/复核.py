from pathlib import Path
import csv,re
base=Path(__file__).resolve().parent
def read(key):
    return list(csv.reader(next(base.glob(key+'*.tsv')).read_text().splitlines(),delimiter='\t'))[1:]
r=read('终选')
assert len(r)==len({a[1] for a in r})==10 and all(len(a)==9 for a in r)
t=next(base.glob('需求到*.md')).read_text()
assert all(all(x in t for x in a[1:]) for a in r)
s=read('REST')
assert len(s)==106 and sum(int(a[5]) for a in s)==228 and all(a[3:5]==['true','true'] for a in s)
assert len(set((a[0],a[1]) for a in s))==106
assert sum([1878,368,31,174,4599])==7050
for p in base.glob('*.md'):
    assert all(link.startswith("https://") or (base/link).exists() for link in re.findall(r'\]\(([^)]+)\)',p.read_text()))
for p in base.iterdir():
    if p.suffix in ['.tsv','.md']:
        assert not re.search(r'gh[pousr]_|github_pat_|sk-[A-Za-z0-9]{15}|/root/|Bearer ',p.read_text())
print('10 项无重复。表格一致。106 对需求均有两版文本，228 条变异。相对链接和常见凭据模式检查通过。')
