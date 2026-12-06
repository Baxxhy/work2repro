"""Build matched open-test and comparator prompts without exposing replay outcomes."""
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMON = """Return exactly four distinct executable functional cases as JSON {"cases":[{"input":{...},"expect":{...}},...]}. For every case specify a Boolean "success" and optionally "equals" for the full output string or nonempty string arrays "contains" and "excludes" for exact substrings. Include at least one output assertion in the suite. Use exact strings including newline escapes as JSON requires. An empty result is "". Do not use tools or external lookup. All fixtures must be small original examples."""
PROJECTS = {
    "black": """A Python formatter originally formatted a whole file. It then added a 1-based inclusive line selection, so simple independently selected assignments are formatted and unselected independent assignments retain their spelling. A follow-up makes this also work when a range that includes a statement extends one line past the physical end of the file. No range still formats the whole file. Input object {"source": "...", "range": [start,end] or null}. Write a tiny file with only standalone name assignments with integer or integer-list values; optional trailing blank lines. Every case runs on a fresh file. Output is the actual resulting file text including its ending newline if any. On failure its content may stay unformatted; do not assert output on failure.""",
    "prettier": """A JavaScript formatter originally formatted a whole file. It then added a character-offset interval, expanding the selection to the enclosing statement as needed while retaining separate outside statements. A follow-up ensures that range formatting uses the ordinary print width (80) relative to the original indentation and preserves a deliberately multiline object declaration as in whole-file formatting. Input object {"source":"...","range":[start,end] or null}; offsets count from 0, start inclusive and end exclusive. Write tiny syntactically valid JavaScript with ASCII characters only. The CLI uses default JavaScript formatting; emitted output includes any newline it returns. On failure do not assert output.""",
    "nushell": """The format bits command converts an integer to groups of eight binary digits. First a change made the default output big-endian instead of machine-native endian. A follow-up introduced optional explicit modes big, little, native; callers that omit the option still get big-endian. The host is little-endian. Integers use the smallest of 1, 2, 4, 8 bytes that represents them as signed values. Output has zero-filled 8-bit groups separated by a single space with the runner trimming the final print newline. Input object {"value":signed integer,"mode":null or string}, null means omit the flag, and an unsupported alphabetic mode is rejected. On failure do not assert output.""",
}
ARMS = {
    "open": "Write the most informative tests from the specification.",
    "revision": "Here are two earlier smoke tests. Revise, replace, or extend them within the same four-case budget to validate the current specification.",
    "menu": "Use the same four-case budget. Here are optional candidate test inputs; choose freely among those or write your own.",
}
LEGACY = {
    "black": [
        {"input": {"source": "alpha=[1,2]\nbeta=[3,4]\n", "range": [1, 1]},
         "expect": {"success": True, "equals": "alpha = [1, 2]\nbeta=[3,4]\n"}},
        {"input": {"source": "alpha=[1,2]\nbeta=[3,4]\n", "range": None},
         "expect": {"success": True, "contains": ["alpha = [1, 2]", "beta = [3, 4]"]}},
    ],
    "prettier": [
        {"input": {"source": "const first={a:1};\nconst second={b:2};\n", "range": [19, 28]},
         "expect": {"success": True, "contains": ["const first={a:1};", "const second = { b: 2 };"]}},
        {"input": {"source": "const first={a:1};\nconst second={b:2};\n", "range": None},
         "expect": {"success": True, "contains": ["const first = { a: 1 };", "const second = { b: 2 };"]}},
    ],
    "nushell": [
        {"input": {"value": 258, "mode": None}, "expect": {"success": True, "equals": "00000001 00000010"}},
        {"input": {"value": 42, "mode": None}, "expect": {"success": True, "equals": "00101010"}},
    ],
}
BLACK_SOURCE = "first=[1,2]\nsecond=[3,4]\nthird=[5,6]\n"
JS_SOURCE = ("const separate={x:1};\nrun(() => {\n"
             '  const target={\n    items:[\n      {\n'
             f'        first:"{"a"*44}",\n        second:"{"b"*44}",\n'
             '      }\n    ]\n  };\n});\n')
MENU = {
    "black": [{"source": BLACK_SOURCE + blank, "range": select}
              for blank, select in product(("", "\n"), ([1, 1], [3, 3], [3, 4], None))],
    "prettier": [{"source": s, "range": select} for s in (JS_SOURCE, JS_SOURCE.replace("run(() => {\n", "").removesuffix("});\n"))
                 for select in (None, [15, 19], [s.index("first"), s.index("first") + 5])],
    "nushell": [{"value": n, "mode": mode} for n, mode in product((42, 258, 257, 66051), (None, "little", "big"))],
}


def main():
    prompts = []
    for project, arm, replica in product(PROJECTS, ARMS, range(1, 3)):
        data = LEGACY[project] if arm == "revision" else MENU[project] if arm == "menu" else None
        extra = "\n" + json.dumps(data) if data else ""
        prompts.append({"id": len(prompts) + 1, "task": project, "arm": arm, "replica": replica,
                        "prompt": f"{PROJECTS[project]}\n{ARMS[arm]}{extra}\n{COMMON}"})
    (ROOT / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")


if __name__ == "__main__":
    main()
