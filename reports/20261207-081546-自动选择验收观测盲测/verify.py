"""Check source masking, prompt pairing and every scored detection independently."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(filename):
    return json.loads((ROOT / filename).read_text())


def votes(mask):
    return {offset for offset in range(8) if mask & (1 << offset)}


def main():
    requests = read("冻结请求-12-07.json")
    task_data = read("离线评分观测-12-07.json")
    contracts = read("contracts.json")
    summary = read("盲测汇总-12-07.json")
    blocks = defaultdict(dict)
    for request in requests:
        name = request["task"]
        contract = contracts[name]
        task = task_data[name]
        prefix, cases = request["prompt"].split("Candidates (one JSON object per line):\n")
        assert prefix.startswith("Design a fixed-budget acceptance suite from the requirement. Do not use tools.")
        assert contract["description"] in prefix
        candidates = [json.loads(line) for line in cases.splitlines()]
        assert len(candidates) == len(task["inputs"])
        for position, candidate in enumerate(candidates):
            index = request["order"][position]
            assert candidate.pop("id") == f"I{position + 1:02}"
            assert candidate == task["inputs"][index]
        blocks[name, request["model"], request["repeat"]][request["arm"]] = cases
    assert len(blocks) == 32
    assert all(block["direct"] == block["obligations"] for block in blocks.values())

    with (ROOT / "逐请求选择与评分-12-07.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 64 and {row["id"] for row in rows} == {entry["id"] for entry in requests}
    successes = Counter()
    for row in rows:
        if row["status"] != "valid":
            continue
        task = task_data[row["task"]]
        indexes = json.loads(row["selected"])
        assert len(indexes) == len(set(indexes)) == 4
        terminal = set().union(*(votes(task["terminal"][i]) for i in indexes))
        all_targets = set(range(task["targets"]))
        collected = terminal.copy()
        if row["extra"]:
            extra = int(row["extra"])
            assert extra in indexes and contracts[row["task"]]["event"]
            collected.update(votes(task["full"][extra]))
        success = collected == all_targets
        feasible = any(terminal | votes(task["full"][i]) == all_targets for i in indexes)
        assert success == (row["all_targets"] == "True")
        assert feasible == (row["possible_with_best_extra"] == "True")
        assert len(collected) == int(row["selected_targets"])
        successes[row["arm"]] += int(success)
    assert all(count == summary["overall"][arm]["all_targets"] for arm, count in successes.items())
    print("32 对提示拥有完全相同的候选和顺序，且候选段仅含输入。")
    print("独立逐请求核对检出目标、可行的过程位置和执行预算。")


if __name__ == "__main__":
    main()
