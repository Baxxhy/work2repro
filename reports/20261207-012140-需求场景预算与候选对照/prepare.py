"""Build a fixed public requirement domain and hidden native checks from historical artifacts."""
import csv
import importlib.util
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent
HISTORY = ARCHIVE / "20261207-011145-公开契约与历史功能缺陷盲测"
NATIVE = ARCHIVE / "20261207-003014-真实连续需求跨项目筛查"
PANDAS = ARCHIVE / "20261206-203429-数据分析库规则交互回放"

SPECS = {
    "packaging": ("A final-release wildcard prefix requirement ==release.* compares epochs (omitted is zero) "
                  "and then compares numeric release components in order. If the candidate is shorter than "
                  "the required prefix, append zeros. Both values use the same chosen epoch. "
                  "The prefix begins with 1 and has zero components except the final value tail. The candidate "
                  "begins with 1 and otherwise uses zeros. Candidate width is the number of its components. "
                  "The prefix width is candidate width + gap. Return {'matches': boolean}.",
                  {"epoch": [0, 2], "width": [2, 3], "gap": [0, 1, 2], "tail": [0, 1]}),
    "pathspec": ("The root .gitignore contains two lines in this order: .* and !**/node_modules/**. "
                 "A literal dot starts the first pattern. The path is a never tracked file <tree>/<middle>/<file>. "
                 "A negation may override earlier matching exclusion, but cannot include a file whose parent "
                 "directory remains excluded. **/ can match at any depth and /** matches the subtree. "
                 "Return {'ignored': boolean} according to Git.",
                 {"tree": ["vendor", "node_modules"], "middle": ["bin", ".bin"], "file": ["x.txt", ".x.txt"]}),
    "pandas": ("Group two rows by key and sum their values [2,3]. The keys are ['x', null] if missing "
               "is true and ['x','x'] otherwise. Categorical keys declare categories x and y. "
               "When kind is categorical and observed is false, return all categories including empty ones with "
               "sum zero. Otherwise only actual observed keys appear. When dropna is false, "
               "present missing keys form one group named <NA>; otherwise those rows are dropped. "
               "Return {'groups': object mapping group label to integer sum}.",
               {"kind": ["object", "categorical"], "observed": [False, True], "dropna": [False, True],
                "missing": [False, True]}),
    "django": ("Compute a full-partition SQLite window sum. The five rows, in output order, are "
               "(a,2),(b,3),(a,4),(a,7),(b,5). The ordering parameter accepts an omitted value, an "
               "explicit empty list or tuple (both mean no ordering), or ordering by amount. All are "
               "valid. When exclude_current is true, omit the current row from that row's partition sum; "
               "otherwise sum the full partition. Return {'accepts': boolean, 'values': list or null}.",
               {"ordering": ["omitted", "empty_list", "empty_tuple", "amount"], "exclude_current": [False, True]}),
    "nushell": ("Format each integer as space-separated zero-padded groups of eight binary digits. "
                "Use the smallest of 1, 2, 4 and 8 bytes that can represent it as a signed integer. "
                "The default is big-endian. Explicit modes big and little select those orders; native "
                "uses this little-endian host. An invalid mode is rejected. "
                "Return {'accept': boolean, 'output': string or null}.",
                {"number": [42, 258, 66051, 257], "mode": ["default", "big", "little", "native", "invalid"]}),
    "sklearn": ("This is a public get_tags contract in scikit-learn. For the chosen estimator, public "
                "input_tags.sparse must truthfully describe whether fit accepts the supplied ordinary finite "
                "six-row two-feature CSR classification matrix, and fitting the dense matrix keeps the usual "
                "behavior. Cases are default logistic regression, decision tree classifier, random forest "
                "classifier, K-nearest neighbors classifier, GaussianNB, StandardScaler with or without "
                "centering, and PCA with one component using arpack or full SVD. "
                "Return {'tag': boolean, 'csr': boolean, 'dense': boolean}.",
                {"case": ["logistic", "decision_tree", "random_forest", "neighbors", "gaussian_nb",
                          "scaler_center", "scaler_no_center", "pca_arpack", "pca_full"]}),
}
ARMS = {
    "fields": "Using the contract and allowed field values, choose the four most useful distinct inputs.",
    "menu": "Using the contract and candidate menu, choose the four most useful distinct inputs.",
    "hypotheses": "Before choosing your four inputs, briefly reason about two plausible incorrect "
    "interpretations of the contract and which inputs would distinguish them. Put this reasoning in "
    "an optional JSON string called rationale; the tests still use the same fields and budget.",
}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def domain(fields):
    return [dict(zip(fields, values, strict=True)) for values in product(*fields.values())]


def load_historical():
    result = load_module("continuous_score", NATIVE / "score.py").tables()
    targets = {
        "django": ("django_window", (0, 1, 2)),
        "nushell": ("format_bits", (0, 1, 2)),
        "sklearn": ("sparse_tags", (0, 1)),
    }
    tables = {}
    for task, (history, indexes) in targets.items():
        keys, rows = result[history]
        tables[task] = [{"input": c, "ref": rows[tuple(c[k] for k in keys)][0],
                        "controls": [rows[tuple(c[k] for k in keys)][i] for i in indexes[1:]]}
                       for c in domain(SPECS[task][1])]
    rows = list(csv.DictReader((PANDAS / "control-原生结果-12-06.csv").open()))
    tables["pandas"] = []
    for row in rows:
        case = json.loads(row["input"])
        selected = {key: case[key] for key in ("kind", "observed", "dropna")}
        selected["missing"] = None in case["keys"]
        correct = json.loads(row["oracle"])
        assert correct == json.loads(row["2.0.0"])
        assert json.loads(row["1.4.4"]) == json.loads(row["1.5.1"])
        tables["pandas"].append({"input": selected, "ref": {"groups": correct},
                                "controls": [{"groups": json.loads(row[v])} for v in ("1.4.4", "1.5.0")]})
    history = load_module("historical_replay", HISTORY / "replay.py")
    pathcases = domain(SPECS["pathspec"][1])
    payload = [{"path": "/".join(c.values())} for c in pathcases]
    old, fixed = history.execute("pathspec_144", payload)
    git = history.git_expectations([c["path"] for c in payload])
    assert fixed == [{"value": decision} for decision in git]
    tables["pathspec"] = [{"input": c, "ref": {"ignored": yes}, "controls": [{"ignored": before["value"]}]}
                          for c, yes, before in zip(pathcases, git, old, strict=True)]

    versioncases = domain(SPECS["packaging"][1])
    payload = []
    for c in versioncases:
        base, epoch, tail = c["width"], c["epoch"], c["tail"]
        marker = f"{epoch}!" if epoch else ""
        candidate = ".".join(["1", *["0"] * (base - 1)])
        width = base + c["gap"]
        prefix = ".".join(["1", *["0"] * (width - 2), str(tail)]) if width > 1 else str(tail)
        payload.append({"spec": f"=={marker}{prefix}.*", "candidate": f"{marker}{candidate}"})
    old, fixed = history.execute("packaging_712", payload)
    tables["packaging"] = []
    for case, before, after in zip(versioncases, old, fixed, strict=True):
        width = case["width"] + case["gap"]
        expected = case["tail"] == (1 if width == 1 else 0)
        assert after == {"value": expected}
        tables["packaging"].append({"input": case, "ref": {"matches": expected},
                                    "controls": [{"matches": before["value"]}]})
    return tables


def main():
    tables = load_historical()
    entries = []
    for task, (requirement, fields) in SPECS.items():
        cases = domain(fields)
        assert len(cases) == len(tables[task])
        for arm, instruction in ARMS.items():
            for repeat in range(1, 3):
                prompt = (f"Design four distinct executable tests for this public requirement.\n{requirement}\n"
                          'Return JSON only: {"cases":[{"input":{"the real keys":"their values"},'
                          '"expect":{"real observed keys":"your expected values"}}]}. '
                          "Every expectation must supply all fields named in the requirement. "
                          "Don't use tools.\n"
                          f"Input fields and allowable values: {json.dumps(fields)}\n{instruction}")
                if arm == "menu":
                    selected = cases if repeat == 1 else list(reversed(cases))
                    prompt += "\nFull candidate menu, without outcomes: " + json.dumps(selected)
                entries.append({"id": len(entries) + 1, "task": task, "arm": arm,
                                "repeat": repeat, "prompt": prompt})
    (ROOT / "hidden.json").write_text(json.dumps(tables, indent=2) + "\n")
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")


if __name__ == "__main__":
    main()
