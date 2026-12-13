from pathlib import Path
from collections import Counter
import csv, re, json, subprocess, sys
base=Path(__file__).resolve().parent
def read(name):
    return (base/name).read_text(encoding='utf-8-sig')
def rows(file):
    return list(csv.DictReader(read(file).splitlines()))
papers=rows('需求规约论文对照-12-13.csv')
assert len(papers)==len({r['论文入口'] for r in papers})==len({r['题名'] for r in papers})==20
assert sum(r['来源口径'].startswith('arXiv') for r in papers)==10
assert Counter(r['编号'][0] for r in papers)==dict(A=7,B=4,C=5,D=2,E=2)
cards=read('逐篇证据与输入条件-12-13.md')
for r in papers:
    assert r['题名'] in cards and r['论文入口'] in cards and r['补充入口'] in cards
    assert all(v for k,v in r.items() if k!='补充入口')
for path in base.glob('*'):
    if path.is_file():
        s=read(path.name)
        assert not re.search(r'gh[pousr]_[a-zA-Z0-9]{25,}|github[_]pat_|sk-[A-Za-z0-9_-]{26,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|https?://[^/\s]+@',s)
        if path.suffix=='.md':
            for u in re.findall(r'\]\(([^)]+)\)',s):
                assert u.startswith('https://') or (base/u).is_file(),u
for script,file in [('规约生成测试.py','示例回放-12-13.json'),('复核既有诊断.py','既有任务逐条复核-12-13.csv')]:
    assert subprocess.check_output([sys.executable,str(base/script)])==(base/file).read_bytes()
demo=json.loads(read('示例回放-12-13.json'))
assert len(demo['生成的测试输入'])==6
assert [[sum(bool(v) for k,v in impl.items() if k.startswith(group)) for group in ['合规','违规']] for impl in demo['各检查拒绝实现的输入_空表示全通过'].values()]==[[0,2],[0,3],[0,4],[1,4]]
prior=rows('既有任务逐条复核-12-13.csv')
eligible=[r for r in prior if int(r['可编码规则'])]
assert len(eligible)==3 and sum(int(r['抽取的检查']) for r in eligible)==11
assert len({r['任务'].split('.')[0] for r in prior})==8
print('20 项来源、文献卡与分组、相对链接、常见凭据模式、示例四种判据、24 份诊断复核通过。')
