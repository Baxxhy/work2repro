"""Independently check frozen inputs, scope and scoring."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(filename):
    return json.loads((ROOT / filename).read_text())


def bits(mask):
    return {bit for bit in range(8) if mask & (1 << bit)}


def main():
    requests = load("冻结请求-12-07.json")
    keyed = {request["id"]: request for request in requests}
    evidence = load("原生评分证据-12-07.json")["evidence"]
    groups = defaultdict(dict)
    for request in requests:
        options = request["prompt"].split("Frozen inputs:\n", 1)[1].split(
            "\nCandidate implementation excerpts,", 1
        )[0]
        actual = [json.loads(line) for line in options.splitlines()]
        expected = [{"id": f"C{position+1}", **evidence[request["task"]]["inputs"][index]}
                    for position, index in enumerate(request["positions"])]
        assert actual == expected
        assert ("Candidate implementation excerpts" in request["prompt"]) == (request["info"] == "source")
        assert len(request["positions"]) == len(set(request["positions"])) == 4
        groups[request["plan"]][request["info"], request["mode"]] = actual
    assert len(groups) == 24 and all(len(group) == 4 for group in groups.values())
    for group in groups.values():
        cases = list(group.values())
        assert all(case == cases[0] for case in cases)

    with (ROOT / "逐请求评分-12-07.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 96
    count = Counter()
    for row in rows:
        if row["status"] != "valid":
            continue
        metadata = keyed[row["id"]]
        task = evidence[row["task"]]
        required = set(range(task["targets"]))
        terminal = set.union(set(), *(bits(task["terminal"][i]) for i in metadata["positions"]))
        extra = int(row["extra_index"])
        assert extra in metadata["positions"]
        actual = terminal | bits(task["full"][extra])
        assert (actual == required) == (row["all_targets"] == "True")
        count[row["info"], row["mode"]] += actual == required
    summary = load("源码与预测汇总-12-07.json")["overall"]
    for (info, mode), hits in count.items():
        assert summary[f"{info}/{mode}"]["all_targets"] == hits
    extra_requests = load("补测/冻结请求-12-07.json")
    paired = defaultdict(dict)
    for request in extra_requests:
        paired[request["plan"]][request["info"]] = request
    assert len(paired) == 8
    for requests_by_info in paired.values():
        writer, reader = (requests_by_info[key] for key in ("extra_writer", "input_buffer"))
        assert writer["positions"] == reader["positions"]
        writer_prefix, writer_piece = writer["prompt"].split("\nAdditional candidate implementation excerpt:\n")
        reader_prefix, reader_piece = reader["prompt"].split("\nAdditional candidate implementation excerpt:\n")
        assert writer_prefix == reader_prefix
        assert len(writer_piece.splitlines()) == len(reader_piece.splitlines()) == 37
    extra = load("补测/路径对照结果-12-07.json")
    by_id = {request["id"]: request for request in extra_requests}
    truth = load("原生评分证据-12-07.json")["event_truth"]["ripgrep"]
    within_scope = Counter()
    required_checks = Counter()
    for row in extra["rows"]:
        assert row["status"] == "valid"
        request = by_id[row["id"]]
        scope = row["info"]
        task = evidence["ripgrep"]
        for index, estimate in zip(request["positions"], row["event_predictions"]):
            if task["inputs"][index]["buffer"] == "line":
                required_checks[scope] += 1
                within_scope[scope] += estimate[1] == truth[str(index)][1]
    assert required_checks == {"extra_writer": 14, "input_buffer": 14}
    assert within_scope["extra_writer"] == 0 and within_scope["input_buffer"] == 10
    assert extra["summary"]["paired"] == {"both": 4, "neither": 3, "input_only": 1}
    print("8 对路径补测共享相同输入及提示前缀，两组只分别追加 37 行代码。核对行缓冲预测 0/14 与 10/14。")
    print("24 套在四个条件中共享相同四输入和顺序。96 份请求未包含原生观察数据。")
    print("独立按目标集合核对了有效计划的观察预算及完整检出。")


if __name__ == "__main__":
    main()
