"""Prepare a matched free-input test design from public pre-fix specifications."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent
ITER = json.loads(next(ARCHIVE.glob("20261204-132739*/tasks.json")).read_text())
PKG = json.loads(next(ARCHIVE.glob("20261204-132110*/blind.json")).read_text())[:3]
PATHSPEC = json.loads(next(ARCHIVE.glob("20261204-135100*/clarified.json")).read_text())[0]
PATHSPEC = PATHSPEC.replace("Return only JSON with a cases array; each case has path (a simple relative POSIX filename) and ignored (boolean). Use no tools.", "")
SPECS = {
    "all_unique": (ITER[0]["doc"], "items (list of strings); key (none, lower, or custom_lower); "
                   "key_truth (true or false, used only when key is custom_lower; custom_lower "
                   "is callable, performs str.lower and has the selected truth value); expected (boolean)."),
    "split_before": (ITER[1]["doc"], "items (list of integers); maxsplit (integer from -1 through 8); "
                     "use predicate x % 2 == 0; expected (list of integer lists)."),
    "interleave_evenly": (ITER[2]["doc"], "iterables (list of lists of integers); lengths "
                          "(null for omitted, or matching list of lengths); expected (list of integers)."),
    "packaging_493": (PKG[0], "left, right, candidate (strings); expected (boolean)."),
    "packaging_561": (PKG[1], "spec, candidate (strings); expected (boolean)."),
    "packaging_712": (PKG[2], "spec, candidate (strings); expected (boolean)."),
    "pathspec_144": (PATHSPEC, "path (a simple relative POSIX filename); expected (boolean, true means ignored)."),
}
COMMON = """Choose exactly four distinct functional inputs. Return only a JSON object {"cases":[...]}.
Each case uses the schema below. Use no tools and do not ask for any implementation or feedback.
Any custom key is only specified via the JSON record. Do not include executable source code.
"""
ARMS = {
    "direct": "Use the public contract to select the four most useful checks.",
    "contrast": "Look for combinations where changing one condition changes which rule applies. "
                "Choose contrasting inputs that distinguish plausible behaviors while retaining the four-check budget.",
}


def main():
    prompts = []
    for task, (requirement, schema) in SPECS.items():
        for arm, instruction in ARMS.items():
            for repeat in range(1, 3):
                text = f"{requirement}\n\n{COMMON}\nSchema: {schema}\n{instruction}"
                prompts.append({"id": len(prompts) + 1, "task": task, "arm": arm, "repeat": repeat, "prompt": text})
    (ROOT / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")


if __name__ == "__main__":
    main()
