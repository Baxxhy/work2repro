"""Independently check the native run census and the archived report totals."""
from collections import defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(filename):
    return json.loads((ROOT / filename).read_text())


runs = read("时序窗口逐次原生复跑-12-07.json")
observations = defaultdict(dict)
for row in runs:
    key = (row["version"], row["window_ms"], row["repeat"])
    assert row["case"] not in observations[key]
    assert row["open_ms"] >= row["window_ms"]
    assert row["exit"] in (0, 1)
    observations[key][row["case"]] = row
assert len(observations) == 18 and all(len(values) == 93 for values in observations.values())
version_set = {version for version, _, _ in observations}
assert version_set == {"14.1.1", "15.0.0", "15.1.0"}
losses = []
for window in (150, 400, 750):
    previous, current, repair = (observations[version, window, 1] for version in sorted(version_set, key=lambda item: tuple(map(int, item.split(".")))))
    assert set(previous) == set(current) == set(repair)
    scoped = {case for case, run in previous.items()
              if json.loads(case)["buffer"] == "line" and run["early_count"] > 0}
    assert len(scoped) == 37
    for case in scoped:
        early = len(previous[case]["final_lines"])
        assert previous[case]["early_count"] == repair[case]["early_count"] == early
        assert current[case]["early_count"] == 0
        for field in ("exit", "final_lines", "final_replacements"):
            assert current[case][field] == repair[case][field]
    changed_replacement = {case for case in scoped if previous[case]["final_replacements"] != current[case]["final_replacements"]}
    assert len(changed_replacement) == 5
    assert all(not previous[case]["final_replacements"] and current[case]["final_replacements"]
               for case in changed_replacement)
    losses.append(scoped)
assert losses[0] == losses[1] == losses[2]

metrics = read("等输入验收对照-12-07.json")
assert metrics["ripgrep"]["loss_identity_invariant"]
assert metrics["click"]["stable_and_valid"] == 19
assert metrics["click"]["smoke_missed_retained_value_loss"] == 2
assert metrics["attrs"]["historical_inputs"] == 40
assert metrics["attrs"]["terminal_collisions_for_hook_change"] == 16

print("独立复核了 18 个版本、窗口与重复组合，共 1,674 次执行。")
print("三个窗口的 37 个时序见证身份一致，其中 5 个带有新增替换结果。")
