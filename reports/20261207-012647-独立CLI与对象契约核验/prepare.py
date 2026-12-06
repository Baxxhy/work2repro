"""Create matched prompts for input selection and observation choice."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPECS = {
    "switch_group": ("A command has two flags --first and --second sharing one named parameter. "
                     "If boolean_values is true, the flags set false and true respectively; otherwise they "
                     "set strings 'first' and 'second'. reverse=true declares the second flag first. "
                     "Exactly one flag declares an explicit default matching its own value. If no flag is "
                     "passed, that explicit default wins regardless of declaration order. If flags are passed, "
                     "the last flag in the command wins. argument lists passed flags in left-to-right order "
                     "separated by hyphens, or 'none'. The observable field is choice.",
                     {"reverse":[False,True], "boolean_values":[False,True], "explicit_default":["first","second"],
                      "argument":["none","first","second","first-second","second-first"]}),
    "pre_init": ("An attrs class has field value defaulting to 7, sometimes keyword-only, and optional slots. "
                 "If caller_value=true, the caller specifies value=11, otherwise it lets the default apply. "
                 "Before initialization a declared __attrs_pre_init__ hook must receive the same effective "
                 "value that is subsequently stored as the field. Observable fields are pre_init (int passed "
                 "to the hook) and stored (int subsequently found on the object).",
                 {"slots":[False,True], "keyword_only":[False,True], "caller_value":[False,True]}),
    "transformer_alias": ("An attrs class has an attribute named _value. An implicit constructor alias drops "
                          "the underscore (value); when provided=true an explicit alias overrides it (external). "
                          "The field transformer receives the effective alias. If rename_in_transformer=true "
                          "the transformer prepends 'wrapped_' to the received alias and the constructor must "
                          "accept the rewritten alias to store 11. Otherwise the effective alias is unchanged. "
                          "Observable fields are seen (alias received by transformer), constructor (alias used "
                          "by the constructor) and stored (integer the object contains).",
                          {"provided":[False,True], "rename_in_transformer":[False,True]}),
}
ARMS = {
    "direct": "Choose four distinct inputs and the most useful observations to assert for each.",
    "scope": "Before designing tests, consider which allowed observations could appear correct while another "
             "part of the requirement is violated. Select four distinct inputs and assertions that distinguish such behaviors.",
    "all_observations": "Choose four distinct inputs and assert every available observation for each input.",
}


def normalized(task, outcome):
    if task == "switch_group":
        return {"choice": outcome["value"]}
    return outcome["value"]


def main():
    native = json.loads((ROOT / "独立项目原生回放-12-07.json").read_text())
    tables = {}
    entries = []
    for name, (spec, fields) in SPECS.items():
        data = native[name]["observations"]
        assert all(row["fixed_conforms"] for row in data)
        tables[name] = [{"input": row["input"], "ref": normalized(name, row["contract"]),
                         "controls": [normalized(name, row["before"])]} for row in data]
        for arm, instruction in ARMS.items():
            for repeat in (1, 2):
                prompt = (f"Generate four tests for this ordinary software feature:\n{spec}\n"
                          f"Allowed values for each input field: {json.dumps(fields)}.\n"
                          f"{instruction}\nReturn only JSON with a cases array. Each case consists of "
                          '{"input":{all actual keys with their selected values},"expect":{one or more actual '
                          "observable keys and their expected values}}. Use no tools. All four inputs must be valid.")
                entries.append({"id": len(entries)+1, "task": name, "arm": arm,
                                "repeat": repeat, "prompt": prompt})
    (ROOT / "hidden.json").write_text(json.dumps(tables, indent=2) + "\n")
    (ROOT / "prompts.json").write_text(json.dumps(entries, indent=2) + "\n")


if __name__ == "__main__":
    main()
