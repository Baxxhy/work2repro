"""Compare finalized Stage 4/5 results on the full Lite manifest."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

METRICS = ("sound", "gold_firings", "cross_firings", "detected", "scorable")
def read(path):
    return json.loads(path.read_text())

def score(directory, pairs):
    run, = (directory / "output/runs").iterdir()
    stats = read(run / "pipeline_stats.json")
    assert {2, 3, 4, 5} <= set(stats["stages_run"])
    report = read(run / "eval_reports/per_baseline.json")["local_codex_gpt-6-luna"]
    cross = set(report["negative_controls"]["cross_spec_firing_certs"])
    rows = {}
    for line in (run / "differential/all_results.jsonl").read_text().splitlines():
        item = json.loads(line)
        tag = f'{item["baseline"]}_{item["model"]}'
        assert tag == "local_codex_gpt-6-luna"
        for spec_id, outcome in item["per_spec"].items():
            key = item["instance_id"], spec_id
            if key not in pairs:
                continue
            assert key not in rows
            fired = "::".join((key[0], tag, spec_id)) in cross
            rows[key] = {
                "sound": outcome["valid_cert"] is True and not fired,
                "gold_firings": outcome["gold_firing"] is True,
                "cross_firings": fired,
                "detected": outcome["missed"] is False,
                "scorable": outcome["valid_cert"] is not None,
            }
    assert set(rows) == pairs and report["counts"]["certs"] == len(pairs)
    for metric in METRICS:
        assert sum(row[metric] for row in rows.values()) == report["counts"][metric], metric
    return rows

def compare(ref, trial, keys):
    out = {}
    for metric in METRICS:
        count = Counter((ref[k][metric],trial[k][metric]) for k in keys)
        promoted, demoted = count[False,True], count[True,False]
        out[metric] = dict(baseline=demoted+count[True,True], trial=promoted+count[True,True],
                           both=count[True,True], baseline_only=demoted, trial_only=promoted,
                           neither=count[False,False])
    return out

if __name__ == "__main__":
    baseline, experiment = map(Path,sys.argv[1:])
    manifest = baseline.parent / "data/lite_set.tsv"
    pairs = {tuple(line.split()) for line in manifest.read_text().splitlines()
             if line.strip() and not line.startswith("#")}
    assert len(pairs) == 100
    old, new = score(baseline,pairs), score(experiment,pairs)
    projects = defaultdict(set)
    for key in pairs:
        projects[key[0].split(".",1)[0]].add(key)
    result = {
        "total": len(pairs),
        "metrics": compare(old,new,pairs),
        "project_counts": {project: len(keys) for project,keys in sorted(projects.items())},
        "per_project": {project: compare(old,new,keys) for project,keys in sorted(projects.items())},
        "sound_changes": [{"instance_id": key[0], "spec_id": key[1],
                           "baseline": old[key], "trial": new[key]}
                          for key in sorted(pairs) if old[key]["sound"] != new[key]["sound"]],
    }
    print(json.dumps(result,indent=2))
