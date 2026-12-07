"""Build blind prompts and separate historical evidence for offline scoring."""
import argparse
import importlib.util
import json
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = "20261207-081001-执行预算与观察上限对照/evaluate_budget.py"
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
TASKS = ("ripgrep", "pre_init", "transformer_alias", "switch_group", "pathspec", "pandas", "nushell", "click_prompt")


def prior_module(repository):
    path = repository / "reports" / PRIOR
    spec = importlib.util.spec_from_file_location("frozen_budget_evaluation", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def click_task(repository, module):
    commit, dirname = module.CLICK_SOURCE
    names = ("s1-m1-4", "s1-m1-4-s2-2", "s1-m1-4-wide")
    observations = []
    for name in names:
        record = module.source(repository, commit, dirname + f"交付/{name}/result.json")
        first, second = record["runs"]
        assert first == second
        observations.append(first["results"])
    baseline, *children = observations
    rows = []
    for name in sorted(baseline):
        # Scope is the operational requirement that an already accepted case
        # can still execute. Prompt wording was explicitly allowed to change.
        failures = [baseline[name]["exit"] == 0 and child[name]["exit"] != 0 for child in children]
        assert failures[0] == failures[1]
        rows.append(({"check": name}, int(failures[0])))
    inputs, masks = zip(*rows)
    return module.Task("click_prompt", list(inputs), list(masks), list(masks), 1)


def full_prompt(config, candidates, arm):
    change = (
        "Before choosing, identify which requirements must continue to hold after the change. "
        "Consider a plausible incorrect implementation that would pass the routine checks, "
        "and choose the input and observation that could distinguish it."
        if arm == "obligations" else
        "Choose the most effective acceptance checks for the requirement. "
        "Use the candidate inputs and available observations to cover expected behavior."
    )
    supplemental = (
        f"You may choose at most one of your four candidate IDs for extra observation: {config['event']}."
        if config["event"] else "No extra observation is available; use null."
    )
    return (
        "Design a fixed-budget acceptance suite from the requirement. Do not use tools.\n"
        + config["description"] + "\n"
        + "Every chosen input yields this terminal observation: " + config["terminal"] + ".\n"
        + supplemental + "\n" + change + "\n"
        + 'Return only a JSON object with keys "inputs", "extra", and "reason". '
          '"inputs" must contain four distinct candidate IDs, "extra" must be null or one chosen ID, '
          'and "reason" is at most 32 words. Do not invent inputs.\n'
        + "Candidates (one JSON object per line):\n"
        + "\n".join(json.dumps(entry, ensure_ascii=True, sort_keys=True) for entry in candidates)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    module = prior_module(args.repository)
    historical = {
        task: module.task_from_rows(task, rows)
        for source in module.SOURCES
        for task, rows in module.source(args.repository, *source).items()
    }
    historical["ripgrep"] = module.ripgrep(args.repository)
    historical["click_prompt"] = click_task(args.repository, module)
    contracts = json.loads((ROOT / "contracts.json").read_text())
    evidence = {name: vars(historical[name]) for name in TASKS}
    prompts = []
    for index, name in enumerate(TASKS):
        config = contracts[name]
        task = historical[name]
        for repeat in range(2):
            order = list(range(len(task.inputs)))
            Random(20261207 + index * 113 + repeat).shuffle(order)
            candidates = [{"id": f"I{position + 1:02}", **task.inputs[i]} for position, i in enumerate(order)]
            for model_number, model in enumerate(MODELS, 1):
                for arm in ("direct", "obligations"):
                    identifier = f"t{index + 1:02}-m{model_number}-r{repeat + 1}-{arm}"
                    prompts.append({
                        "id": identifier, "task": name, "model": model, "repeat": repeat + 1,
                        "arm": arm, "order": order, "prompt": full_prompt(config, candidates, arm),
                    })
    assert len(prompts) == 64
    for filename, data in (("冻结请求-12-07.json", prompts), ("离线评分观测-12-07.json", evidence)):
        (ROOT / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
