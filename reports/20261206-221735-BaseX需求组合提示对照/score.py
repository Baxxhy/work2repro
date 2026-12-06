"""Score frozen XQuery examples on one compliant control and three faulty versions."""
import argparse
import csv
import json
import re
import subprocess
from pathlib import Path

TOKENS = re.compile(
    r"""(?P<node><([A-Za-z_][A-Za-z0-9_-]*)>[A-Za-z0-9 _-]*</\2>)|(?P<string>'(?:[^']|'')*'|"(?:[^"]|"")*")|(?P<variable>\$[A-Za-z_][\w-]*)|"""
    r"(?P<word>[A-Za-z_][\w-]*(?::[A-Za-z_][\w-]*)?)|(?P<number>\d+(?:\.\d+)?)|"
    r"(?P<separator>[:=><+\-*/,.!(){}\[\]#?;|])|(?P<space>\s+)"
)
WORDS = set("""
abs array:flatten array:get array:members array:size array:sort concat data declare
deep-equal default collation else eq false fn:abs fn:data fn:sort fn:deep-equal fn:string
fn:string-join for function if in let lower-case name number return sort string
string-join string-length substring then true upper-case xs:integer xs:string xs:anyAtomicType
item text as count sum fn:sum codepoint-equal fn:count fn:lower-case fn:upper-case fn:number
and or ne lt le ge gt
""".split())
LIKELY_SORT = re.compile(r"(?<![\w:-])(?:fn:sort|sort|array:sort)\s*\(")


def permitted(query):
    if not isinstance(query, str) or not LIKELY_SORT.search(query):
        return False
    offset = 0
    for token in TOKENS.finditer(query):
        if token.start() != offset or token.lastgroup == "word" and token.group() not in WORDS:
            return False
        offset = token.end()
    return offset == len(query) and len(query) <= 3000


def run_query(query, path, workspace):
    cmd = ["java", "-Xmx128m", f"-Duser.home={workspace}", f"-Dorg.basex.path={workspace}",
           "-cp", path, "org.basex.BaseX", "-q", query]
    try:
        call = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=12)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "output": "", "error": ""}
    error = next((line.strip() for line in call.stderr.splitlines()
                  if "Exception" in line or line.startswith("[")), "")
    return {"status": "ok" if call.returncode == 0 else "error",
            "output": call.stdout, "error": error.replace(str(workspace), "<sandbox>")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("native", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root, preds, out = (path.resolve() for path in (args.native, args.predictions, args.output))
    workspace = root / "prompt_sandbox"
    workspace.mkdir(exist_ok=True)
    original = root / "new"
    src = original / "basex-core/src/main/java/org/basex/query/func/fn/FnSort.java"
    historical = src.read_text()
    guard = "if(exprs.length > 1) {\n      final FItem key"
    assert historical.count(guard) == 1
    compliant = historical.replace(guard, guard.replace("> 1", "> 2"))
    assert compliant.count("m.diff(n, coll, sf.info)") == 1
    assert compliant.count("return (int) (s1 - s2);") == 1
    variants = {
        "compliant": compliant,
        "historical_missing_key": None,
        "ignores_collation": compliant.replace("m.diff(n, coll, sf.info)", "m.diff(n, sf.sc.collation, sf.info)"),
        "reverses_ties": compliant.replace("return (int) (s1 - s2);",
                                           "return s1 == s2 ? i2.compareTo(i1) : (int) (s1 - s2);"),
    }
    classpaths = {}
    for key, content in variants.items():
        components = [original / "classes", original / "basex-core/src/main/resources"]
        if content is not None:
            overlay = root / ("prompt-" + key)
            overlay.mkdir(exist_ok=True)
            patched = overlay / "FnSort.java"
            patched.write_text(content)
            subprocess.run(["javac", "--release", "8", "-cp", str(components[0]),
                            "-d", str(overlay), str(patched)], check=True)
            components.insert(0, overlay)
        classpaths[key] = ":".join(map(str, components))

    reports = []
    for index in range(1, 7):
        session = f"{index:02}"
        group = "direct" if index <= 3 else "interaction"
        cases = json.loads((preds / f"pred-{session}.json").read_text())["cases"]
        for number, case in enumerate(cases, 1):
            query, expected = case.get("query"), case.get("expected")
            row = {"session": session, "group": group, "test": number, "query": query,
                   "expected": expected, "eligible": False, "outcomes": {}}
            reports.append(row)
            if number > 4 or not permitted(query) or not isinstance(expected, str):
                continue
            row["eligible"] = True
            for variant, cp in classpaths.items():
                row["outcomes"][variant] = run_query(query, cp, workspace)
            baseline = row["outcomes"]["compliant"]
            row["valid"] = baseline["status"] == "ok" and baseline["output"] == expected

    (out / "逐测试结果-12-06.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n")
    with (out / "逐会话结果-12-06.csv").open("w", newline="") as stream:
        definitions = list(variants)[1:]
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("session", "group", "generated", "eligible", "valid", *definitions))
        for index in range(1, 7):
            identifier = f"{index:02}"
            group = "direct" if index <= 3 else "interaction"
            rows = [r for r in reports if r["session"] == identifier]
            valid = [row for row in rows if row.get("valid")]
            detected = [any(row["outcomes"][bug]["status"] != "ok"
                            or row["outcomes"][bug]["output"] != row["expected"] for row in valid)
                        for bug in definitions]
            writer.writerow((identifier, group, len(rows), sum(row["eligible"] for row in rows),
                             len(valid), *[int(flag) for flag in detected]))


if __name__ == "__main__":
    main()
