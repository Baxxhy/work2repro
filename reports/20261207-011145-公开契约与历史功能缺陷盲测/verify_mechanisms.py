"""Verify replay versions and vary the boundary conditions of a real packaging fix."""
from itertools import product
import json
from replay import execute, git_expectations

WITNESSES = {
    "all_unique": ({"items": ["A", "a"], "key": "custom_lower", "key_truth": False},
                   {"value": True}, {"value": False}),
    "split_before": ({"items": [], "maxsplit": 0}, {"value": [[]]}, {"value": []}),
    "interleave_evenly": ({"iterables": [], "lengths": None}, {"exception": "IndexError"}, {"value": []}),
    "packaging_493": ({"left": "~=1.18", "right": "~=1.18.0", "candidate": "1.19.5"},
                      {"value": True}, {"value": False}),
    "packaging_561": ({"spec": "==1.02.*", "candidate": "1.2.9"}, {"value": False}, {"value": True}),
    "packaging_712": ({"spec": "==2!1.0.0.0.*", "candidate": "2!1.0.0"},
                      {"value": False}, {"value": True}),
    "pathspec_144": ({"path": "node_modules/.bin/z.txt"}, {"value": True}, {"value": False}),
}


def main():
    anchors = []
    for task, (case, old, fixed) in WITNESSES.items():
        before, after = execute(task, [case])
        assert (before[0], after[0]) == (old, fixed), (task, before, after)
        anchors.append({"task": task, "input": case, "before": before[0], "after": after[0]})
    assert git_expectations([WITNESSES["pathspec_144"][0]["path"]]) == [False]

    rows = []
    for epoch, width, gap, final in product((0, 2), (1, 2, 3), (1, 2, 3), (0, 1)):
        prefix = ".".join(["1", *("0" for _ in range(width + gap - 2)), str(final)])
        version = ".".join(["1", *("0" for _ in range(width - 1))])
        marker = f"{epoch}!" if epoch else ""
        rows.append({"epoch": epoch, "candidate_components": width, "width_gap": gap, "last_component": final,
                     "spec": f"=={marker}{prefix}.*", "candidate": f"{marker}{version}", "authority": final == 0})
    before, after = execute("packaging_712", rows)
    for row, old, fixed in zip(rows, before, after, strict=True):
        assert fixed == {"value": row["authority"]}
        row.update(before=old["value"], after=fixed["value"], difference=old != fixed)
    print(json.dumps({"known_historical_witnesses": anchors, "epoch_padding_controls": rows}, indent=2))


if __name__ == "__main__":
    main()
