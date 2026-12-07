"""Recheck retrieval scoring, stack labels and equal-context trial inputs."""
from collections import defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(filename):
    return json.loads((ROOT / filename).read_text())


def main():
    ranking = read("检索排序-12-07.json")["rankings"]
    targets = read("源码行标签-12-07.json")
    scores = read("检索得分-12-07.json")
    assert len(targets) == 8
    for method in scores:
        hit_count = 0
        for case, labels in targets.items():
            top = ranking[case][method][:5]
            assert len(top) == 5
            assert all(0 < window["end"] - window["start"] + 1 <= 48 for window in top)
            hit_count += any(
                target["path"] == chunk["path"] and chunk["start"] <= target["line"] <= chunk["end"]
                for target in labels for chunk in top
            )
        assert scores[method]["line_hit_at_5"] == hit_count
    assert scores["bm25"]["line_hit_at_5"] == scores["facets"]["line_hit_at_5"] == 4
    assert scores["facets_links"]["line_hit_at_5"] == 1
    stack = read("运行栈源码锚点-12-07.json")
    assert len(stack) == 4 and all(row["gold_frame_at_same_read"] for row in stack)
    assert all(row["before_close"] == "" and row["after_close"] == "WARN selected\n" for row in stack)
    assert all(row["longest_stdin_read"] >= 0.2 for row in stack)

    predictions = read("已检索源码的观测选择-12-07.json")["summary"]
    assert predictions["all"]["bm25"]["all_targets"] == 18
    assert predictions["all"]["facets_links"]["all_targets"] == 15
    requests = read("运行栈下游/下游冻结请求-12-07.json")
    groups = defaultdict(dict)
    for request in requests:
        groups[request["plan"]][request["info"]] = request
    assert len(groups) == 8
    for pair in groups.values():
        lexical, traced = pair["lexical"], pair["stack"]
        assert lexical["positions"] == traced["positions"]
        assert len(lexical["source_windows"]) == len(traced["source_windows"]) == 5
        assert lexical["source_windows"][:4] == traced["source_windows"][:4]
        highest = traced["source_windows"][4]
        assert highest["path"] == stack[0]["project_frames"][0]["path"]
        assert highest["start"] <= stack[0]["project_frames"][0]["line"] <= highest["end"]
    print("8 项检索评分、4 次运行栈与 8 对同五片段下游输入核验通过。")


if __name__ == "__main__":
    main()
