"""Freeze position-balanced reviews of already validated ordinary functional suites."""
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MATCHED = ROOT.parent / "20261207-014724-相同组合覆盖的验收对照" / "相同覆盖的原生正反例-12-07.json"
SPECS = {
    "pandas": ("There are two rows with values 2 and 3. Their keys are x and either x or a missing value, "
               "depending on the missing flag. Categorical keys declare categories x and y. Group by key and "
               "sum the values. For a categorical key and observed=false, include empty named categories "
               "with sum zero. The dropna option controls missing keys separately: retain a present missing "
               "key as group <NA> when false, and discard it when true."),
    "pathspec": ("A local file is at tree/middle/file. The two ordered ignore patterns are .* and "
                 "!**/node_modules/**. A dot is literal here and matches names beginning with a dot. "
                 "A later negation can override an earlier exclusion. A file whose parent remains ignored "
                 "cannot be re-included. **/ can match any depth and /** matches the subtree."),
    "packaging": ("The package version has same epoch as a wildcard prefix. Its numeric release components "
                  "begin with 1, followed by zeros, with width components in total. The prefix has width+gap "
                  "components, begins with 1, and uses zeros except the last component tail. The candidate "
                  "matches if its prefix agrees with the wildcard prefix, padding missing candidate components "
                  "with zeros. An omitted epoch equals zero, and nonzero matching epochs follow the same rule."),
    "switch_group": ("Two flags share a command parameter. With boolean_values=true the first flag sets false "
                     "and the second true; otherwise they set the corresponding strings. The declaration order "
                     "is reversed if reverse=true; the explicit_default identifies the flag with an explicit default. "
                     "If no flag is supplied, the explicit default wins regardless of order. If one or more flags "
                     "are supplied, the last supplied flag sets the parameter."),
    "polars": ("An inner table join matches integer keys. The left fixture, in source order, is "
               "[(1,'A'),(0,'B'),(2,'C')] plus [(0,'D'),(1,'E')] if duplicates=true. The right fixture is "
               "[(0,9),(1,8),(2,7)]. Each result row is [key,left label,right rank]. left_first selects left "
               "row order first and right order for ties; false selects right row order first and left order "
               "for ties. If keep_keys is first_two, filter to key<2. Apply the offset and length to the "
               "result in the requested order."),
}
CUES = {
    "pandas": "When dropna=false, an implementation drops unobserved categorical categories, even if observed=false.",
    "pathspec": ("A buggy shortcut treats the currently hidden parent itself as excluding its ordinary non-hidden "
                 "leaf, even where the later rule overrides the earlier ignore for that directory. It leaves "
                 "normal and explicitly re-included hidden file names otherwise as expected."),
    "packaging": ("An implementation compares version prefixes without padding missing release components when "
                  "the shared epoch is nonzero, while it handles padding normally at epoch zero."),
    "switch_group": ("If neither flag is supplied and the first-declared option has boolean flag value false, "
                     "an implementation returns that implicit false rather than the later option's explicit true. "
                     "Other behavior is unchanged."),
    "polars": ("The implementation takes the slice in input-key order before restoring requested left order. "
               "It consequently may pick a different set of rows when left and input-key order disagree."),
}
ARMS = {
    "direct": "Review the two suites and choose the one giving stronger evidence about the public contract.",
    "counterfactual": ("Infer plausible wrong interpretations from the requirement. Review both suites for "
                       "an asserted case whose outcome would differ under such a mistake, then judge evidence."),
    "given_fault": "Identify which suite actually rejects the stated faulty interpretation.",
}


def hypothetical(task, row):
    inp, ref = row["input"], row["ref"]
    if task == "pandas":
        if inp["kind"] == "categorical" and not inp["dropna"]:
            return {"groups": {k: v for k, v in ref["groups"].items() if k != "y"}}
    if task == "pathspec":
        if inp["tree"] == "node_modules" and inp["middle"] == ".bin" and not inp["file"].startswith("."):
            return {"ignored": True}
    if task == "packaging":
        if inp["epoch"] and inp["gap"]:
            return {"matches": False}
    if task == "switch_group":
        if not inp["reverse"] and inp["boolean_values"] and inp["explicit_default"] == "second" and inp["argument"] == "none":
            return {"choice": False}
    if task == "polars":
        earlier = [(1, "A"), (0, "B"), (2, "C")]
        if inp["duplicates"]:
            earlier.extend([(0, "D"), (1, "E")])
        rank = {0: 9, 1: 8, 2: 7}
        all_rows = [(i, [key, label, rank[key]]) for i, (key, label) in enumerate(earlier)
                    if inp["keep_keys"] == "all" or key < 2]
        if inp["left_first"]:
            ordered = sorted(all_rows, key=lambda entry: entry[1][0])
            offset = inp["offset"]
            return {"rows": [entry[1] for entry in sorted(ordered[offset:offset + inp["length"]])]}
    return ref


def main():
    examples = json.loads(MATCHED.read_text())
    prompts = []
    for task, (arm, swap) in product(SPECS, product(ARMS, (False, True))):
        options = examples[task]["examples"]
        wrong, right = options
        assert wrong["status"] == "misses_at_least_one_target" and right["status"] == "detects_all_targets"
        check = [any(hypothetical(task, row) != row["ref"] for row in option["rows"]) for option in options]
        assert check == [False, True], (task, check)
        target = 1 if task == "pandas" else 0
        for option in options:
            for row in option["rows"]:
                assert row["controls"][target] == hypothetical(task, row), (task, row, hypothetical(task, row))
        order = options[::-1] if swap else options
        tests = {letter: [{"input": row["input"], "expect": row["ref"]} for row in option["rows"]]
                 for letter, option in zip(("A", "B"), order, strict=True)}
        info = f"Faulty interpretation to check: {CUES[task]}\n" if arm == "given_fault" else ""
        prompt = (f"Public contract: {SPECS[task]}\n{info}{ARMS[arm]} "
                  "Both suites have four valid tests and pass on the correct behavior. "
                  "Use the inputs and expected results, not style or suite length. "
                  'Return only JSON {"choice":"A, B or tie","reason":"up to 35 words identifying a specific '
                  f'input and behavior if possible"}}. No external tools.\n{json.dumps(tests)}')
        prompts.append({"id": len(prompts)+1, "task": task, "arm": arm, "expected": "A" if swap else "B",
                        "prompt": prompt})
    (ROOT / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")


if __name__ == "__main__":
    main()
