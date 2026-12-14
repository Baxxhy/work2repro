from pathlib import Path
import re,csv
base=Path(__file__).resolve().parent
def records(name):
    return list(csv.reader(next(base.glob(name+'*.tsv')).read_text().splitlines(),delimiter='\t'))[1:]
rr=records("项目")
assert len(rr)==len({r[0] for r in rr})==14
assert sum(r[2].startswith('独立基准') for r in rr)==6
assert all(len(r)==9 and all(r) for r in rr)
data=records('需求文件')
assert len(data)==106 and sum(int(r[5]) for r in data)==228
for svc,n,m in [('fastapi',63,141),('todoapp',14,22),('nestjs-realworld',29,65)]:
    subset=[r for r in data if r[0]==svc]
    assert [int(r[1]) for r in subset]==list(range(1,n+1))
    assert all(r[1]==r[2] and r[3:5]==['true','true'] and re.fullmatch('[0-9a-f]{40}',r[6]) for r in subset)
    assert sum(int(r[5]) for r in subset)==m
    print(svc,n,m)
for doc in base.glob("*.md"):
    for url in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
        assert url.startswith('https://') or (base/url).is_file()
for path in base.iterdir():
    if path.suffix in {'.tsv','.md'}:
        assert not re.search(r'gh[pousr]_|github_pat_|sk-[a-zA-Z0-9]{15}|/root/|Bearer ',path.read_text())
print("14 entries, 6 standalone benchmarks. 106 pairs, 228 mutant records. Relative links and credential pattern checks passed.")
