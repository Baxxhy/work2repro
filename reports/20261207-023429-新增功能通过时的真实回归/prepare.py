"""Build requests from observed release history without showing historical outputs."""
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMON = """Return JSON only as {"cases":[{"input":{...},"expect":{...}}, ...]}. Provide exactly four distinct cases, each with at least one Boolean or structured output assertion expressed using the documented keys. Every selected expectation is compared exactly. Do not use tools or external lookup."""
DESCRIPTION = {
    "django": (
        "A local SQLite ORM projects named expressions via values_list. When two projections combine by UNION or "
        "UNION ALL, the resulting tuples must follow the requested expression list of each contributing query. "
        "The harness sorts the resulting rows lexicographically without reordering fields inside a row. "
        "A Reading table has alpha and beta. Left query uses one record with alpha=11, beta=29 and adds a constant "
        "annotation stamp=101. Right query uses alpha=13, beta=41 and adds stamp=201. "
        'Input "join" is single (left alone), union (merge distinct result tuples), or union_all. '
        'Input "order" is a key defined by this map of [left projection, right projection]: '
        '{"fields":[["alpha","beta"],["beta","alpha"]],'
        '"repeat_field":[["alpha","alpha"],["beta","beta"]],'
        '"mixed_front":[["stamp","alpha"],["beta","stamp"]],'
        '"mixed_back":[["alpha","stamp"],["stamp","beta"]],'
        '"mixed_repeat":[["stamp","alpha","alpha"],["beta","stamp","stamp"]],'
        '"repeat_annotation":[["stamp","alpha","stamp"],["beta","stamp","beta"]]}. '
        'Output keys are success and rows. rows is an array of arrays of integers, or null on failure.'
    ),
    "pydantic": (
        "A local serialization API writes a Reading object to JSON. A new field policy lets an amount be "
        "excluded when it is zero. When the policy is enabled, exclude the amount exactly for zero, preserve it "
        "otherwise. When the policy is disabled, include amount even if zero. There is also a field origin. "
        '"kind" is text (a string whose value is "source"), v4 (typed IPv4Address for "192.0.2.1"), '
        'or v6 (typed IPv6Address for "2001:db8::1"). "omit_zero" is a Boolean selecting the amount policy. '
        '"amount" is 0 or 9. "duck" (Boolean) is the serialize_as_any flag of the JSON dump method. '
        'Use only these input keys. Output keys are success and result; result is the parsed JSON object, or null on failure.'
    ),
}
PRESERVE = {
    "django": "Earlier the public API allowed projecting the same expression more than once. Every requested "
              "occurrence must still produce a tuple column, in single and combined queries.",
    "pydantic": "Existing JSON serialization produces the string form of IPv4Address and IPv6Address as origin "
                "even when serialize_as_any is enabled. The new amount policy must preserve this behavior.",
}
SMOKE = {
    "django": [{"input": {"join": "single", "order": "repeat_field"},
                "expect": {"success": True, "rows": [[11, 11]]}},
               {"input": {"join": "union", "order": "fields"},
                "expect": {"success": True, "rows": [[11, 29], [41, 13]]}}],
    "pydantic": [{"input": {"kind": "v4", "omit_zero": False, "amount": 9, "duck": True},
                  "expect": {"success": True, "result": {"origin": "192.0.2.1", "amount": 9}}},
                 {"input": {"kind": "text", "omit_zero": False, "amount": 0, "duck": False},
                  "expect": {"success": True, "result": {"origin": "source", "amount": 0}}}],
}


def main():
    prompts = []
    for model, task, arm, replica in product(("gpt-6-luna", "gpt-6.2-sol"), DESCRIPTION,
                                            ("latest_only", "full_history", "revise_old"), range(1, 4)):
        history = "" if arm == "latest_only" else "\n" + PRESERVE[task]
        tests = "\nRevise these existing smoke tests, replacing or extending them within the same budget.\n" + json.dumps(SMOKE[task]) if arm == "revise_old" else ""
        prompt = f"{DESCRIPTION[task]}{history}{tests}\n{COMMON}"
        prompts.append({"id": len(prompts) + 1, "model": model, "task": task,
                        "arm": arm, "replica": replica, "prompt": prompt})
    (ROOT / "prompts.json").write_text(json.dumps(prompts, indent=2) + "\n")


if __name__ == "__main__":
    main()
