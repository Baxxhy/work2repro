"""Re-score the announced feature without one undocumented corner-case behavior."""
import json

from evaluate import ROOT, summarize


def main():
    source = ROOT / "代理逐次验收原始观察-12-07.json"
    original = json.loads(source.read_text())
    rows = []
    for row in original:
        if row["project"] == "more-itertools" and "problem" not in row:
            row = dict(row)
            row["new_failed"] = [x for x in row["new_failed"] if x != "strict_no_columns"]
            row["new_pass"] = not row["new_failed"]
        rows.append(row)
    report = summarize(rows, "-除去未文档化空列行为")
    for row in report:
        print(row)


if __name__ == "__main__":
    main()
