"""Evaluate each generated oracle against the public contract's positive and negative controls."""
import argparse
import ast
from collections import defaultdict
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
OPERATIONS = {fn.__name__: fn for fn in (len, all, any, range, sorted, set, tuple, abs, enumerate)}
NODES = (ast.Expression, ast.Load, ast.Store, ast.Name, ast.Constant, ast.List, ast.Tuple, ast.Set,
         ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.cmpop, ast.UnaryOp, ast.unaryop,
         ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod,
         ast.Subscript, ast.Slice, ast.Call, ast.GeneratorExp, ast.ListComp, ast.SetComp,
         ast.comprehension, ast.IfExp)


class NormalizeCalls(ast.NodeTransformer):
    def visit_Call(self, node):
        node = self.generic_visit(node)
        method = node.func
        if (isinstance(method, ast.Attribute) and isinstance(method.value, ast.Name)
                and method.value.id == "value" and method.attr == "index"):
            return ast.copy_location(ast.Call(func=ast.Name(id="index", ctx=ast.Load()),
                                              args=[method.value, *node.args], keywords=node.keywords), node)
        return node


def compile_oracle(expression, normalize):
    if not isinstance(expression, str) or len(expression) > 1200:
        raise ValueError("expression missing or too long")
    tree = ast.parse(expression, mode="eval")
    permitted = OPERATIONS.keys() | {"index", "zip"} if normalize else OPERATIONS
    if normalize:
        tree = ast.fix_missing_locations(NormalizeCalls().visit(tree))
    for node in ast.walk(tree):
        if not isinstance(node, NODES):
            raise ValueError(type(node).__name__)
        if isinstance(node, ast.Constant):
            if type(node.value) not in (int, float, bool, type(None)):
                raise ValueError("restricted constant")
            if type(node.value) in (int, float) and abs(node.value) > 1000:
                raise ValueError("out-of-range constant")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in permitted:
                raise ValueError("restricted call")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise ValueError("private name")
        if isinstance(node, ast.comprehension) and isinstance(node.iter, ast.Call):
            if node.iter.func.id == "range" and any(
                    isinstance(arg, ast.Constant) and abs(arg.value) > 30 for arg in node.iter.args):
                raise ValueError("range size")
    return compile(tree, "<oracle>", "eval")


def verdict(program, outcome):
    try:
        result = eval(program, {"__builtins__": {}, **OPERATIONS, "index": list.index, "zip": zip, **outcome})
    except (NameError, IndexError, TypeError, ValueError, ArithmeticError) as error:
        return type(error).__name__
    return result if type(result) is bool else "non_boolean"


def score_suite(model, entry, cases, normalize):
    identifier = entry["id"]
    status_path = ROOT / model / f"status-{identifier:02}.json"
    status = json.loads(status_path.read_text()) if status_path.exists() else {}
    path = ROOT / model / f"raw-{identifier:02}.txt"
    try:
        if not status.get("captured") or not path.exists():
            raise ValueError("uncaptured")
        response = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", path.read_text().strip())
        expressions = json.loads(response)
        if not isinstance(expressions, list) or len(expressions) != len(cases):
            raise ValueError("wrong shape")
        programs = [compile_oracle(expression, normalize) for expression in expressions]
    except (SyntaxError, ValueError) as error:
        return [{"case": i + 1, "status": str(error), "multiple": len(case["positive"]) > 1}
                for i, case in enumerate(cases)]
    rows = []
    for i, (case, program) in enumerate(zip(cases, programs), 1):
        positive = [verdict(program, outcome) for outcome in case["positive"]]
        negative = [verdict(program, outcome) for outcome in case["negative"].values()]
        errors = sum(type(result) is not bool for result in positive + negative)
        rows.append({
            "case": i, "status": "runtime_error" if errors else "ok", "multiple": len(positive) > 1,
            "original_accept": positive[0] is True,
            "alternative_reject": any(result is False for result in positive[1:]),
            "violation_accept": any(result is True for result in negative),
            "two_sided": all(result is True for result in positive) and
                         all(result is False for result in negative),
            "legal_alternatives": len(positive) - 1,
            "violations": len(negative),
            "expression": expressions[i - 1],
            "positive_results": json.dumps(positive),
            "negative_results": json.dumps(dict(zip(case["negative"], negative))),
        })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normalize", action="store_true")
    normalize = parser.parse_args().normalize
    entries = json.loads((ROOT / "prompts.json").read_text())
    cases = json.loads((ROOT / "frozen.json").read_text())
    output = []
    groups = defaultdict(list)
    for model in MODELS:
        for entry in entries:
            task, arm = entry["task"], entry["arm"]
            rows = score_suite(model, entry, cases[task], normalize)
            groups[model, task, arm].append(rows)
            for row in rows:
                output.append({"model": model, "task": task, "arm": arm, "repeat": entry["repeat"],
                               "input": json.dumps(cases[task][row["case"] - 1]["input"]), **row})
    filename = "逐输入断言评分-12-07.csv" if normalize else "严格协议逐输入-12-07.csv"
    with (ROOT / filename).open("w", newline="") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=list(dict.fromkeys(key for row in output for key in row)),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    for (model, task, arm), suites in groups.items():
        complete = sum(all(row["status"] == "ok" for row in suite) for suite in suites)
        scored = [row for suite in suites for row in suite if row["status"] == "ok"]
        intact_suites = [suite for suite in suites if all(row.get("original_accept") for row in suite)]
        alternatives = [row for suite in intact_suites for row in suite if row["multiple"] and row["status"] == "ok"]
        print(model, task, arm, f"complete={complete}/2", f"original={len(intact_suites)}/2",
              f"alternative_reject={sum(row['alternative_reject'] for row in alternatives)}/{len(alternatives)}",
              f"violation_accept={sum(row['violation_accept'] for row in scored)}/{len(scored)}",
              f"both={sum(row['two_sided'] for row in scored)}/{len(scored)}")


if __name__ == "__main__":
    main()
