"""核对本目录中的论文统计、文献卡和相对链接。"""
import csv
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

root = Path(__file__).resolve().parent
csv_file, = root.glob("*.csv")
with csv_file.open(encoding="utf-8-sig", newline="") as stream:
    rows = list(csv.DictReader(stream))
cards, = root.glob("逐篇*.md")
summary, = root.glob("*综述*.md")
card_text = cards.read_text()
report = summary.read_text()
assert len(rows) == len({r["论文入口"] for r in rows}) == 36
assert len({r["编号"] for r in rows}) == len({r["英文题名"].casefold() for r in rows}) == 36
assert Counter(r["编号"][0] for r in rows) == {"A": 11, "B": 9, "C": 8, "D": 8}
assert Counter(r["年份"] for r in rows) == {"2025": 17, "2026": 19}
assert sum(r["收录状态"] == "正式刊会" for r in rows) == 32
assert sorted(Counter(r["领域大类"] for r in rows).values()) == [4, 5, 6, 6, 7, 8]
assert "11/28（39.3%）" in report and "17/28（60.7%）" in report
for row in rows:
    heading = "### " + row["编号"] + "　" + row["英文题名"]
    assert card_text.count(heading) == 1, heading
    for key in ("方法与接入方式", "原文证据", "适用边界或阅读解释", "论文入口"):
        assert row[key] and row[key] in card_text, (row["编号"], key)
    for key in ("论文入口", "全文或补充入口"):
        if row[key]:
            url = urlsplit(row[key])
            assert url.scheme == "https" and url.netloc, row[key]
for path in root.glob("*.md"):
    for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", path.read_text()):
        if "://" not in target:
            assert (root / target).is_file(), (path.name, target)
print("通过：36 篇、36 个唯一题名、逐篇文献卡对齐、年份与分组、正式发表状态、应用分布、URL 格式及本地相对链接。")
