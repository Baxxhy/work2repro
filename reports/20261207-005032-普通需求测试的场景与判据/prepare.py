"""Freeze matched oracle-generation prompts from the independently validated inputs."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = {
    "topo": ("Return a topological ordering of a directed graph, as NetworkX topological_sort does. "
             "The result contains each node in the graph exactly once and for each directed edge u to v, "
             "u precedes v. If no topological ordering exists, reject.",
             [("chain",), ("fork",), ("different_priority",), ("empty_edges",)]),
    "heap": ("Convert the supplied list into a min-heap in place, as Python heapq.heapify does. "
             "The final list contains the same items with multiplicity, and at each parent position k the "
             "parent is no larger than its existing children at 2*k+1 and 2*k+2.",
             [("mixed",), ("duplicates",), ("descending",), ("already_heap",)]),
    "lex": ("Return the lexicographically first topological ordering according to the given key. "
            "The ascending direction uses each node's integer value as its key, and descending uses "
            "the negated value. Include each node once, honor each dependency, and reject cycles.",
            [("fork", "descending"), ("empty_edges", "descending"),
             ("different_priority", "ascending"), ("cycle", "ascending")]),
    "quantiles": ("Compute three quartile cuts for n=4 under Python 3.13 statistics.quantiles. "
                  "Sort the m observations. Associate the i-th observation (1-indexed) with percentile "
                  "(i-1)/(m-1) for inclusive or i/(m+1) for exclusive, then linearly interpolate or "
                  "extrapolate from the surrounding two observations to reach .25, .5 and .75. "
                  "Return the sole observation three times if m=1.",
                  [("distinct", "inclusive"), ("uneven", "exclusive"),
                   ("two_values", "exclusive"), ("one_value", "inclusive")]),
}
FORMAT = """Use one assertion per listed test input and retain all four tests.
Return a JSON array of exactly four strings in the input order, with no prose.
Each string is a Python boolean expression deciding whether an observed result conforms.
The only observed-result variables are value (the resulting list, or None if rejected)
and rejected (boolean). Available expression features: literals, boolean and numeric
operators, comparisons, indexing, iteration expressions, and the functions len, all,
any, range, sorted, set, tuple, abs, and enumerate. Do not call methods, use imports,
or refer to runtime functions for the behavior under test. The concrete input can be
embedded as literals. Each test is evaluated on independently supplied observations.
"""
ARMS = ("spec", "one_reference", "two_references")


def main():
    data = json.loads((ROOT / "普通功能原生结果-12-07.json").read_text())["rows"]
    entries = []
    frozen = {}
    for task, (requirement, inputs) in TASKS.items():
        rows = {tuple(row["input"].values()): row for row in data if row["task"] == task}
        selected = [rows[key] for key in inputs]
        frozen[task] = selected
        for arm in ARMS:
            prompt_rows = []
            for row in selected:
                prompt_row = {"input": row["input"]}
                for name in ("nodes", "edges", "values"):
                    if name in row:
                        prompt_row[name] = row[name]
                if arm != "spec":
                    number = row.get("observations", 1) if arm == "two_references" else 1
                    prompt_row["observed_example_runs"] = row["positive"][:number]
                prompt_rows.append(prompt_row)
            prompt = (f"Write tests for this public functional requirement:\n{requirement}\n"
                      f"{FORMAT}\nInputs and any available execution feedback:\n"
                      f"{json.dumps(prompt_rows)}")
            for repeat in range(1, 3):
                entries.append({"id": len(entries) + 1, "task": task, "arm": arm,
                                "repeat": repeat, "prompt": prompt})
    (ROOT / "frozen.json").write_text(json.dumps(frozen, indent=2) + "\n")
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")


if __name__ == "__main__":
    main()
