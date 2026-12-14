from pathlib import Path
from collections import Counter
import csv,re
root=Path(__file__).resolve().parent
doc=(root/'会议优先的测试生成基准对比-12-14.md').read_text()
rows=list(csv.reader((root/'来源与口径-12-14.tsv').open(),delimiter='\t'))[1:]
assert len(rows)==len(set(r[0] for r in rows))==10
assert all(len(r)==8 and all(r) and '2026' in r[1] for r in rows)
types=[next(x for x in ['CCF A','CCF B','arXiv'] if x in r[1]) for r in rows]
assert types==['CCF A']*5+['CCF B']+['arXiv']*4
paras=[p for p in doc.split('\n\n') if p.startswith('**[')]
assert len(paras)==10
for row,para in zip(rows,paras):
    assert all(url in para for url in row[2:4]),row[0]
for file in root.glob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',file.read_text()):
        assert target.startswith('https://') or (root/target).is_file(),target
print('10 段与来源表逐项一致，内部链接完整。',dict(Counter(types)))
print('分级与指标依据人工查阅的会议目录、论文及作者材料，脚本只检查结构、顺序及链接对应。没有重新执行基准。')
