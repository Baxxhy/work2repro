"""Freeze an independent supplement with the sixth project's observable result."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import polars_native

SPEC = """An inner data-frame join matches integer key and always includes all matches. The left fixture, in
original row order, is [(1,'A'),(0,'B'),(2,'C')] with additional [(0,'D'),(1,'E')] at the end if
duplicates=true. The right fixture, in original row order, is [(0,9),(1,8),(2,7)]. If left_first is true,
the output order is left row order then right row order for ties; if false, right row order then left
row order for ties. Each joined row is [key,left label,right rank]. When keep_keys is first_two,
keep only key < 2, otherwise keep all. Finally, skip offset rows and take up to length rows.
Expect only a rows field containing an array of arrays."""
ARMS = {
    "direct": "Choose four distinct useful inputs and write the complete expected behavior for each.",
    "contrast": "Choose four distinct inputs that would distinguish the stated rules from plausible simplified "
                "interpretations, especially where a relevant condition changes. Write the complete expected behavior.",
}


def main():
    source = json.loads((ROOT.parent / "Polars连接原生回放-12-07.json").read_text())["inputs"]
    assert all(row["after"] == row["authority"] for row in source)
    table = [{"input": row["input"], "ref": row["authority"], "controls": [row["before"]]} for row in source]
    assert any(row["ref"] != row["controls"][0] for row in table)
    entries = []
    for arm, instruction in ARMS.items():
        for repeat in (1, 2):
            prompt = (f"Write tests for this documented ordinary software function.\n{SPEC}\n\n"
                      f"Allowed input fields and values: {json.dumps(polars_native.FIELDS)}. "
                      f"{instruction}\nUse no tools. Return only JSON with a cases array of four elements. "
                      'Each element is {"input":{actual keys and selected values},"expect":{actual keys and values}}.')
            entries.append({"id": len(entries)+1, "task": "polars", "arm": arm, "repeat": repeat, "prompt": prompt})
    (ROOT / "hidden.json").write_text(json.dumps({"polars": table}, indent=2) + "\n")
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")


if __name__ == "__main__":
    main()
