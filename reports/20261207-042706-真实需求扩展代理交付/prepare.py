"""Prepare public requirement prompts from old release source and fixed task metadata."""
import argparse
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = {
    "click": dict(old="8.1.8", ref="8.2.0", path="click/types.py", name="Choice",
                  requirement="Allow Choice to accept a one-shot iterable or enum class and handle "
                  "non-string choices. Match enum names and string forms of other choices, but return "
                  "the original member or object. Expose normalize_choice(self, choice, ctx) for overrides, "
                  "respect context token normalization and case_sensitive, and support help for these choices. "
                  "The old library calls get_metavar(param) and get_missing_message(param) without ctx. "
                  "Available names include ParamType, t, ngettext, _. An import of enum is permitted."),
    "packaging": dict(old="21.3", ref="22.0", path="packaging/utils.py", name="canonicalize_version",
                      requirement="Add a keyword-only strip_trailing_zero=True option. When False, preserve "
                      "all release segment components while still canonicalizing other version parts. "
                      "Continue to return invalid version strings unchanged. Available names include "
                      "Version, InvalidVersion, Union and re."),
    "more-itertools": dict(old="8.14.0", ref="10.6.0", path="more_itertools/more.py", name="sort_together",
                           requirement="Add a final optional strict=False argument. When strict=True, "
                           "raise the existing UnequalIterablesError if any input columns have different "
                           "lengths, including one-shot iterators. Existing zip_equal supports this distinction. "
                           "Retain non-strict behavior, positional arguments and sorting controls. Available "
                           "names include itemgetter, zip_equal and UnequalIterablesError."),
}


def symbol_code(path, name):
    text = path.read_text()
    symbol = next(node for node in ast.parse(text).body if getattr(node, "name", None) == name)
    return ast.get_source_segment(text, symbol)


def prepare(work):
    entries = []
    guard = (
        "Before finalizing, verify by inspection one old default call, an edge case that uses "
        "the old normalization or iteration rules, and a direct new-feature call. Start from "
        "the old code and use the smallest change that retains its callers and outcome types."
    )
    for project, task in TASKS.items():
        code = symbol_code(work / f"{project}-{task['old']}" / task["path"], task["name"])
        base = (
            "Modify the following existing Python source symbol for an upcoming library release. "
            "Return only its full replacement Python code, optionally with an import of enum or a local "
            "standard-library helper if needed. Do not use tools, access files, or consult any version. "
            "Keep compatibility with the rest of the existing module and with unchanged supported behavior. "
            "No network, file access, test stubs, or sample-specific behavior in the returned code.\n\n"
            f"Requested change: {task['requirement']}\n\nCurrent source:\n{code}\n"
        )
        for model in ("gpt-6-luna", "gpt-6.2-sol"):
            for repeat in range(1, 5):
                for arm in ("standard", "preservation"):
                    prompt = base if arm == "standard" else base + "\n" + guard + "\n"
                    entries.append(dict(id=len(entries) + 1, project=project, model=model, repeat=repeat,
                                        arm=arm, prompt=prompt))
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    prepare(parser.parse_args().wheels)
