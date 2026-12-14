import csv, re
from pathlib import Path
root = Path(__file__).resolve().parent
rows=list(csv.reader((root/'来源与口径-12-14.tsv').open(), delimiter='\t'))[1:]
doc=(root/'需求测试生成前沿基准对比-12-14.md').read_text()
assert len(rows)==len(set(row[0] for row in rows))==10
assert all(len(row)==8 and all(row) for row in rows)
assert len(re.findall(r'^\*\*\[',doc,re.M))==10
assert sum('arXiv' in row[1] for row in rows)==4
assert sum('2026' in row[1] for row in rows)==9
for row in rows:
    for url in row[2:4]:
        assert url.startswith('https://') and url in doc,url
for f in root.glob('*.md'):
    for link in re.findall(r'\]\(([^)]+)\)',f.read_text()):
        assert link.startswith('https://') or (root/link).is_file(),link
print('核对通过，10 组数据、10 段说明，2026 年 9 组，2025 年 1 组。论文与数据入口均已对应，内部链接完整。')
print('脚本仅核对归档结构和入口对应关系。论文内容与作者仓库单独查阅，未下载所有数据，未执行基准。')
