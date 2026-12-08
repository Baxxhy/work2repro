"""Pair interim replay verdicts only after gold, mutant and all control arms exist."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

from eval_pipeline.models import SEMANTIC_FAILURE_KINDS, SpecCertOutcome

base, trial = map(Path, sys.argv[1:])
def run(root):
    directory, = (root / "output/runs").iterdir()
    return directory
def read(path):
    return json.loads(path.read_text())
def proof(root, comparable_stems=None):
    groups = defaultdict(dict)
    fields = ("instance_id", "spec_id", "target_state", "triggered", "kind", "error")
    for path in run(root).glob("proof_results/*/*.json"):
        stem = path.stem.rsplit("_gold", 1)[0].rsplit("_mutant", 1)[0].rsplit("_control_", 1)[0]
        if comparable_stems is not None and stem not in comparable_stems:
            continue
        with path.open("rb") as stream:
            stream.seek(-3,2)
            if not stream.read().rstrip().endswith(b"\n}"):
                continue
            stream.seek(0)
            values = {}
            for line in stream:
                name, sep, value = line.partition(b": ")
                name = name.strip().strip(b'"').decode(errors="replace")
                if sep and name in fields:
                    values[name] = json.loads(value.rstrip().removesuffix(b","))
                if name == "coverage":
                    break
        if not set(fields) <= values.keys():
            continue
        control = path.stem.rsplit("_control_",1)[-1] if values["target_state"] == "control" else None
        groups[values["instance_id"],values["spec_id"]][values["target_state"],control] = values
    return groups
def metrics(key, arms):
    gold = arms["gold", None]
    mutant = arms["mutant", None]
    d = SpecCertOutcome(spec_id=key[1], has_certificate=True,
                        gold_kind=gold["kind"], mutant_kind=mutant["kind"],
                        gold_triggered=gold["triggered"], mutant_triggered=mutant["triggered"],
                        gold_error=gold.get("error"), mutant_error=mutant.get("error"))
    cross = any(state == "control" and a["kind"] in SEMANTIC_FAILURE_KINDS
                for (state, _), a in arms.items())
    return dict(scorable=d.valid_cert is not None, gold_firings=d.gold_firing is True,
                cross_firings=cross, detected=d.missed is False, sound=d.valid_cert is True and not cross)
new = proof(trial)
old = proof(base, {f"{instance}_{spec}" for instance, spec in new}) if new else {}
matched = sorted(k for k, arms in new.items() if k in old and arms.keys() == old[k].keys()
                 and {("gold", None), ("mutant", None)} <= arms.keys())
log = (trial / "run.log").read_text()
certs = list(run(trial).glob("baseline_output/local_codex_gpt-6-luna/*.json"))
good = 0
for p in (() if new else certs):
    try:
        c = read(p).get("certificates", {})
    except json.JSONDecodeError:
        continue
    good += bool(c) and all(v.get("code", "").strip() for v in c.values())
print(json.dumps(dict(plans=len(list(trial.glob("plans/*/blueprint.json"))),
    saved=len(certs), generated=None if new else good, proof_arms=sum(map(len,new.values())),
    matched=len(matched), sound_changes=[
        {"instance": key[0], "spec": key[1], "baseline": metrics(key, old[key]), "design1": metrics(key, new[key])}
        for key in matched if metrics(key, old[key])["sound"] != metrics(key, new[key])["sound"]],
    project_counts=Counter(i.split(".")[0] for i,s in matched),
    paired_counts={label: dict(Counter(k for spec in matched for k,v in metrics(spec, groups[spec]).items() if v))
                   for label,groups in [("baseline",old),("design1",new)]},
    stages=re.findall(r"Stage [2345]:[^\n]*",log)[-5:],
    errors=[line[:250] for line in log.splitlines() if re.search("ERROR|compiler failed|Traceback",line)][-6:],
    last=log.splitlines()[-1]),ensure_ascii=False))
