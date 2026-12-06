"""Check the report's denominators, interventions and archived evidence."""

from collections import Counter
import json

from score import ROOT
from verify_dataset import rows


def select(table, **expected):
    return [row for row in table if all(row[key] == value for key, value in expected.items())]


def main():
    table = rows(ROOT / "逐套失效与检出-12-06.csv")
    original = select(table, batch="original")
    assert Counter(row["phase"] for row in original) == {
        "invalid_json": 5, "execution_error": 4, "step_budget": 3,
    }
    assert len(select(original, old_state="True")) == 4
    assert len(select(table, batch="normalized", target_scene="True")) == 2
    assert [row["phase"] for row in select(table, batch="manual")] == [
        "success", "missed_control", "missed_control", "reference_assertions",
    ]
    assert [row["phase"] for row in select(table, batch="oracle_ablation")] == ["missed_control", "success"]

    for task in ("navidrome", "eventq"):
        matched = select(table, batch="matched", task=task)
        evolution = select(table, batch="evolution", task=task)
        assert Counter(row["arm"] for row in matched) == {"plain": 3, "card": 3}
        assert Counter(row["arm"] for row in evolution) == {"direct_revision": 3, "impact_revision": 3}
        assert not select(matched, phase="success")
        assert not select(evolution, phase="success", arm="direct_revision")
        assert len(select(evolution, phase="success", arm="impact_revision")) == 1
        if task == "navidrome":
            assert len(select(matched, old_state="True")) == 6
            assert not select(matched, arm="plain", target_scene="True")
            assert len(select(matched, arm="card", target_scene="True")) == 2
            assert len(select(matched, phase="execution_error")) == 4
            for arm in ("direct_revision", "impact_revision"):
                assert len(select(evolution, arm=arm, phase="invalid_json")) == 1
                assert len(select(evolution, arm=arm, phase="execution_error")) == 1
        else:
            assert len(select(matched, target_scene="True")) == len(select(evolution, target_scene="True")) == 6
            assert sum(int(row["false_assertions"]) for row in matched) == 8
            assert sum(int(row["event_retained_errors"]) for row in matched) == 7
            assert all(int(row["event_retained_errors"]) for row in matched)
            assert len(select(evolution, phase="reference_assertions")) == 5

    intervention = rows(ROOT / "EventQ固定输入断言对照-12-06.csv")
    assert len(intervention) == 18
    assert Counter(row["oracle_arm"] for row in select(intervention, phase="success")) == {"retain_from_default": 5}
    statuses = [json.loads(path.read_text()) for path in (ROOT / "generation-status").glob("status-*.json")]
    assert {entry["id"] for entry in statuses} == set(range(1, 13)) | set(range(21, 33))
    assert all(entry["captured"] and not entry["used_tools"] and entry["exit"] == 0 for entry in statuses)

    historic = rows(ROOT.parent / "20261206-222332-连续需求动机证据总表/逐套失效原因-12-06.csv")
    assert len(historic) == 57 and len({row["project"] for row in historic}) == 8
    assert len(select(historic, category="success")) == 29
    misses = [row for row in historic if row["category"] in {"selection", "both"}]
    assert len(misses) == 16 and len({row["project"] for row in misses}) == 6
    oracle_errors = select(historic, category="assertion")
    assert len(oracle_errors) == 9
    assert Counter(row["project"] for row in oracle_errors) == {"oscar": 3, "EventQ": 5, "packaging": 1}
    assert len(rows(ROOT / "数据工件校验-12-06.csv")) == 7
    print("核对通过：历史 57 套，新生成 24 套，Navidrome 及 EventQ 断言干预，7 条数据证据。")


if __name__ == "__main__":
    main()
