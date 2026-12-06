"""Plot reference milestone records by the loss of a previously passing test."""
import csv
from pathlib import Path
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
labels = {"BurntSushi": "ripgrep", "apache": "Dubbo", "element-hq": "Element Web",
          "navidrome": "Navidrome", "nushell": "Nushell",
          "scikit-learn": "scikit-learn", "zeromicro": "go-zero"}

with (ROOT / "参考判据分层汇总-12-07.csv").open() as handle:
    rows = [r for r in csv.DictReader(handle) if r["scope"] == "all" and r["project"] != "all"]
rows.sort(key=lambda r: int(r["has_prior_pass_nonpassing"]) / int(r["records"]))
names = [labels[r["project"].split("_")[0]] for r in rows]
count = [int(r["records"]) for r in rows]
absent = [int(r["has_pass_to_none"]) for r in rows]
failed = [int(r["has_pass_to_fail"]) for r in rows]
fig, ax = plt.subplots(figsize=(7.2, 3.55), dpi=180, layout="constrained")
ys = list(range(len(rows)))
ax.barh([y - .17 for y in ys], absent, height=.27, label="Passing → outcome absent", color="#216869")
ax.barh([y + .17 for y in ys], failed, height=.27, label="Passing → failing", color="#c26235")
for y, (total, a, b) in enumerate(zip(count, absent, failed, strict=True)):
    for offset, value in ((-.17, a), (.17, b)):
        if value:
            ax.text(value + .25, y + offset, f"{value}/{total}", va="center", fontsize=8)
ax.set_yticks(ys, names)
ax.set_xlim(0, 32)
ax.set_xlabel("Reference classification records with at least one affected test")
ax.xaxis.grid(True, alpha=.18)
ax.set_axisbelow(True)
ax.legend(loc="lower right", frameon=False, fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(ROOT / "参考版本旧测试状态分布-12-07.png", bbox_inches="tight", dpi=200)
