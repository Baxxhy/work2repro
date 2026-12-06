"""Freeze equal-budget functional tests for two formatter release chains."""
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMON = (
    "Choose exactly four distinct cases from the specified finite input domain. Pick a nonempty subset "
    "of observable fields and state exact predicted Boolean values for each case. Return only JSON "
    '{"cases":[{"input":{...},"expect":{...}},...]}. No tools or external lookup.'
)
SPECS = {
    "black": (
        "This Python formatter previously formatted a whole source file. A subsequent release introduced "
        "a line range option: the selected standalone assignments are formatted and others retain their "
        "spelling. A follow-up extends the same behavior to a nonempty selection whose inclusive end reaches "
        "one line past the final assignment, even if the file ends there. The fixture contains three independent "
        "assignments named alpha, beta, gamma. Input padding is a Boolean for one extra trailing blank line. "
        'Input style is "dirty" (each assignment needs spaces inserted) or "clean" (all already styled). '
        'Input window is "whole" (option omitted), "first" (line 1), "middle" (line 2), "last" (line 3), '
        'or "tail" (lines 3 through 4). All combinations are valid. Output accept means success. '
        "first_changed, middle_changed, last_changed each compare the spelling of the corresponding assignment "
        "with the original. Trailing whitespace is outside these observations."
    ),
    "prettier": (
        "This JavaScript formatter previously formatted the whole file. A subsequent release made it possible "
        "to format an interval and leave independent statements outside it unchanged. A follow-up requires "
        "formatting a selected object declaration as in full-file formatting, using its original indentation "
        "and line width. In these fixtures the full-file style keeps the object declaration multiline. The "
        "source has an initial unformatted standalone statement followed by a target object declaration. "
        'Input kind is "top" (both declarations are top-level) or "nested" (target inside a callback). '
        'Input width is "tiny" or "long" for the target property values. Input spaced (Boolean) controls whether '
        'the target assignment already has spaces; the input target also contains a trailing comma to remove. '
        'Input window is "inside" (inside the target property), "outside" (inside the initial statement), '
        'or "whole" (no range). All combinations are valid. Output accept means success. outside_changed '
        "and target_changed report whether the corresponding declarations were rewritten. target_multiline "
        "shows whether the target spans multiple lines."
    ),
}
ARMS = {
    "direct": "Select and assert the most informative functional tests.",
    "reuse": "Revise the previous release's smoke tests below. You may keep, replace or extend them within "
             "the same budget of four. Use the current requirement.",
    "separate": "Allocate coverage for the latest refinement and for behavior previously promised. Select "
                "inputs and assertions that can expose a failure of either promise while the other still holds.",
}
LEGACY = {
    "black": [{"input": {"padding": False, "style": "dirty", "window": "whole"},
               "expect": {"accept": True, "first_changed": True, "last_changed": True}},
              {"input": {"padding": True, "style": "dirty", "window": "first"},
               "expect": {"first_changed": True, "middle_changed": False, "last_changed": False}}],
    "prettier": [{"input": {"kind": "top", "width": "tiny", "spaced": False, "window": "whole"},
                  "expect": {"accept": True, "outside_changed": True}},
                 {"input": {"kind": "top", "width": "long", "spaced": True, "window": "inside"},
                  "expect": {"outside_changed": False, "target_changed": True}}],
}


def main():
    prompts = []
    for project, arm, seed in product(SPECS, ARMS, range(1, 4)):
        old = "\nPrevious smoke tests:\n" + json.dumps(LEGACY[project]) if arm == "reuse" else ""
        prompts.append({"id": len(prompts) + 1, "task": project, "arm": arm, "replica": seed,
                        "prompt": f"{SPECS[project]}\n{ARMS[arm]}{old}\n{COMMON}"})
    (ROOT / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")


if __name__ == "__main__":
    main()
