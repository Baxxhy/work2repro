import csv
from pathlib import Path
import re
from urllib.parse import urlsplit
root = Path(__file__).resolve().parent
with next(root.glob("*.tsv")).open(encoding="utf-8") as f:
    rows = list(csv.reader(f,delimiter="\t"))[1:]
assert len(rows)==len({r[0] for r in rows})==7
report=next(root.glob("仓库*.md")).read_text()
for row in rows:
    assert len(row)==9 and all(row) and all(c in report for c in row)
    assert all(urlsplit(c).scheme=="https" for c in row[-2:])
for path in root.glob("*.md"):
    for url in re.findall(r'\]\(([^)]+)\)',path.read_text()):
        assert url.startswith('https://') or (root/url).is_file()
for path in root.iterdir():
    if path.is_file() and path.suffix in {'.tsv','.md','.txt'}:
        assert not re.search(r'gh[pousr]_|github_pat_|sk-[a-zA-Z0-9]{15}|/root/|Bearer ',path.read_text())
print("7 项唯一，9 列均完整，报告与来源表一致，相对链接有效，未发现常见凭据和本机路径。")
