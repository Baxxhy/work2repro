"""Build matched fixed-input requests and retain ground truth offline."""
import argparse
import csv
import json
from pathlib import Path
from random import Random
import subprocess

ROOT = Path(__file__).resolve().parent
BLIND_SHA = "3a2e0adc1eea66b2f3da52cbf3a4123dfacc92dd"
BLIND = "20261207-081546-自动选择验收观测盲测"
ATTRS_SHA = "b71e8061a252a7ed6f0074925127a039111ca9f7"
ATTRS = "20261207-075355-attrs连续交付的组合义务验证"
TIMING_SHA = "cbd51ae010dad6c610b8f1f3024253c338e99e91"
TIMING = "20261207-080300-终态验收等预算与时序复核"
TASKS = ("pre_init", "transformer_alias", "ripgrep")


def git(repository, sha, directory, file):
    return subprocess.check_output(
        ["git", "-C", str(repository), "show", f"{sha}:reports/{directory}/{file}"], text=True
    )


def read(repository, sha, directory, file):
    return json.loads(git(repository, sha, directory, file))


def attrs_key(values):
    return "pre:" + ":".join(str(int(values[field]))
        for field in ("slots", "keyword_only", "caller_value"))


def target_values(repository, evidence):
    pre, alias, ripgrep = {}, {}, {}
    before, after = (read(repository, ATTRS_SHA, ATTRS, f"官方{version}观测-12-07.json")
                     for version in ("25.3.0", "25.4.0"))
    for index, values in enumerate(evidence["pre_init"]["inputs"]):
        key = attrs_key(values)
        pre[index] = (after[key]["seen"][0], before[key]["seen"][0])
    original = read(
        repository, "5fcb1aaa9f0a2350456fa518cab6839a70a308cc",
        "20261207-012647-独立CLI与对象契约核验", "hidden.json",
    )["transformer_alias"]
    for index, row in enumerate(original):
        assert evidence["transformer_alias"]["inputs"][index] == row["input"]
        alias[index] = (row["ref"]["seen"], row["controls"][0]["seen"])
    raw = read(repository, TIMING_SHA, TIMING, "时序窗口逐次原生复跑-12-07.json")
    for index, scenario in enumerate(evidence["ripgrep"]["inputs"]):
        key = json.dumps(scenario, sort_keys=True)
        values = {row["version"]: row["early_count"] for row in raw
                  if row["case"] == key and row["window_ms"] == 750 and row["repeat"] == 1}
        ripgrep[index] = (values["15.1.0"], values["15.0.0"])
    return {"pre_init": pre, "transformer_alias": alias, "ripgrep": ripgrep}


def build_prompt(contract, options, source_text, mode):
    task = (
        "Choose one input ID for the additional observation. Return only JSON "
        'as {"extra":"C1","reason":"at most 32 words"}.'
        if mode == "direct" else
        "Predict the event value for all four inputs. Use the input's actual integer, string, "
        "or JSON null when a callback receives null. Use the string \"unknown\" for a value "
        "you cannot predict. Predict both the required value and the implementation value. "
        "Base implementation predictions on the supplied implementation if present; otherwise "
        "apply one plausible wrong implementation consistently across all four inputs. "
        'Return only {"predictions":[{"id":"C1","required":0,"implementation":0},'
        '{"id":"C2","required":1,"implementation":0},'
        '{"id":"C3","required":0,"implementation":0},'
        '{"id":"C4","required":0,"implementation":0}],"reason":"at most 32 words"}. '
        "The numeric values in this formatting example are placeholders."
    )
    return (
        "You are verifying ordinary software behavior. Do not use tools. All four inputs "
        "will run with their terminal observations. Only one may additionally observe the event.\n"
        + contract["description"] + "\nTerminal fields: " + contract["terminal"] + ".\n"
        + "Additional event field: " + contract["event"] + ".\n"
        + task + "\nFrozen inputs:\n"
        + "\n".join(json.dumps(option, ensure_ascii=True, sort_keys=True) for option in options)
        + ("\nCandidate implementation excerpts, taken from the version to evaluate:\n" + source_text
           if source_text else "")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    repository = args.repository
    evidence = read(repository, BLIND_SHA, BLIND, "离线评分观测-12-07.json")
    contracts = read(repository, BLIND_SHA, BLIND, "contracts.json")
    rows = list(csv.DictReader(git(repository, BLIND_SHA, BLIND, "逐请求选择与评分-12-07.csv").splitlines()))
    plans = [row for row in rows if row["task"] in TASKS]
    assert len(plans) == 24 and all(row["status"] == "valid" for row in plans)
    source = {task: (ROOT / "公开源码片段" / f"{task}.txt").read_text() for task in TASKS}
    requests = []
    for index, plan in enumerate(plans):
        name = plan["task"]
        positions = json.loads(plan["selected"])
        Random(20261207 + index).shuffle(positions)
        options = [{"id": f"C{position+1}", **evidence[name]["inputs"][i]}
                   for position, i in enumerate(positions)]
        for info in ("contract", "source"):
            for mode in ("direct", "predictions"):
                requests.append({
                    "id": f"p{index+1:02}-{info}-{mode}", "plan": plan["id"], "task": name,
                    "model": plan["model"], "info": info, "mode": mode, "positions": positions,
                    "prompt": build_prompt(contracts[name], options, source[name] if info == "source" else "", mode),
                })
    assert len(requests) == 96
    frozen = {"evidence": {task: evidence[task] for task in TASKS},
              "event_truth": target_values(repository, evidence)}
    for filename, payload in (("冻结请求-12-07.json", requests), ("原生评分证据-12-07.json", frozen)):
        (ROOT / filename).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
