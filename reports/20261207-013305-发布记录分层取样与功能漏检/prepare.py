"""Freeze model prompts and hidden replay checks for the preregistered release sample."""
import json
from pathlib import Path
import native

ROOT = Path(__file__).resolve().parent
SPECS = {
    "rich": (
        "A text stream proxy wraps an underlying stream and writes through a plain console. "
        "Its isatty result is exactly the underlying stream's isatty result (input tty). "
        "Write the word plain; newline controls whether an inline newline follows the word. "
        "flush describes a later explicit flush. Completed lines are printed at once; "
        "incomplete buffered lines appear on flush through console.print with a newline. "
        "Expect object has keys tty (boolean proxy result) and printed (exact string)."),
    "arrow": (
        "Convert a positive or negative elapsed period to an English phrase. Start is the fifteenth day in "
        "January 2025, February 2025, February 2024 for leap_feb, or July 2025. Distance is either exactly seven "
        "days, or exactly one or two calendar months to the equally numbered day. Use automatic granularity: "
        "an exact calendar anniversary uses months independently of days within the months. Seven days is a week. "
        "English singular phrases are 'a week' and 'a month', plural uses '2 months'. "
        "future=true means the described time is later than the reference. If only_distance=true omit future "
        "and past affixes. Otherwise use 'in <phrase>' or '<phrase> ago'. Expect key humanized is the full string."),
    "tablib": (
        "Export a local XLSX sheet with headers ['aa','b'] and one row ['foo','xy'] or ['abcdefg','xy'] "
        "if long_value=true. Output initially contains those two rows. For width=omitted or adaptive, "
        "column width is the maximum character length in its column across header and values. "
        "Width=fixed chooses 10 for each column; width=default leaves each at the reader default 13. "
        "Invalid is a non-supported string width and must yield ValueError. freeze=true freezes the heading row. "
        "Expect keys are status ('ok' or error class), widths (list of two numbers), frozen (boolean), "
        "and rows (two arrays). For an error the last three fields are null."),
    "babel": (
        "Extract one Python translation string from a local file. File named special means special.py, otherwise "
        "ordinary.py. The single message is 'café' if non_ascii or 'tea' otherwise, written in UTF-8 without a "
        "coding directive. The method matches both files as Python source. There is an ordered option rule "
        "special.py for explicit UTF-8, and, only if overlap is true, **.py for Latin-1. "
        "broad_first determines their declaration order. The first matching options rule wins; if none match "
        "the callback receives no encoding, and Python extraction uses UTF-8. Decoding UTF-8 bytes as Latin-1 "
        "is permitted and may change the message text. Expect keys encoding (string or null), messages (array of strings)."),
    "pydantic": (
        "A model declares integer fields first and second. The first field takes 11, with external alias 'alias' "
        "if aliased=true. The second field initially takes 7. Earlier means first was declared before second. "
        "The field validator for second, if uses_previous=true, adds the already-validated first field if available, "
        "otherwise adds zero. Earlier declared fields are available to this callback, regardless of whether that "
        "field has a different input alias. The same rule holds for model validation from JSON or from a "
        "Python mapping. Expect keys first and second (integers)."),
}
ARMS = {
    "direct": "Choose four distinct useful inputs and write the complete expected behavior for each.",
    "contrast": "Choose four distinct inputs that would distinguish the stated rules from plausible simplified "
                "interpretations, especially where a relevant condition changes. Write the complete expected behavior.",
}


def main():
    observations = json.loads((ROOT / "原生版本回放-12-07.json").read_text())
    tables, entries = {}, []
    for name, spec in SPECS.items():
        native_rows = observations[name]["inputs"]
        assert all(row["authority"] == row["after"] for row in native_rows)
        tables[name] = [{"input": row["input"], "ref": row["authority"],
                         "controls": [row["before"]]} for row in native_rows]
        assert any(row["controls"][0] != row["ref"] for row in tables[name])
        for arm, instruction in ARMS.items():
            for repeat in (1, 2):
                prompt = (f"Write tests for this documented ordinary software function.\n{spec}\n\n"
                          f"Allowed input fields and values: {json.dumps(native.DOMAINS[name])}. "
                          f"{instruction}\nUse no tools. Return only JSON with a cases array of four elements. "
                          'Each element is {"input":{actual keys and selected values},"expect":{actual keys and values}}.')
                entries.append({"id": len(entries)+1, "task": name, "arm": arm,
                                "repeat": repeat, "prompt": prompt})
    (ROOT / "hidden.json").write_text(json.dumps(tables, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "prompts.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
