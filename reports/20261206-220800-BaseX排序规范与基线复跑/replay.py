import csv
import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
junit, hamcrest = [str(Path(p).resolve()) for p in sys.argv[2:4]]
out = Path(sys.argv[4]).resolve()
assets = Path(__file__).resolve().parent
new = root / "new"
old = root / "old"
sandbox = root / "sandbox"
sandbox.mkdir(exist_ok=True)
source = new / "basex-core/src/main/java/org/basex/query/func/fn/FnSort.java"
correct_code = source.read_text()
old_condition = "if(exprs.length > 1) {\n      final FItem key"
assert correct_code.count(old_condition) == 1
optional_key_code = correct_code.replace(old_condition, old_condition.replace("> 1", "> 2"))
assert optional_key_code.count("m.diff(n, coll, sf.info)") == 1
modified = {
    "optional_key_control": optional_key_code,
    "ignore_explicit_collation_control": optional_key_code.replace(
        "m.diff(n, coll, sf.info)", "m.diff(n, sf.sc.collation, sf.info)"
    ),
}
overlays = {}
for label, code in modified.items():
    base = root / label
    base.mkdir(exist_ok=True)
    patched = base / "FnSort.java"
    patched.write_text(code)
    overlays[label] = base
    subprocess.run(["javac", "--release", "8", "-cp", str(new / "classes"), "-d", str(base), str(patched)], check=True)

def run(args, cwd=root):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=60)

def java_args(classpath):
    return ["java", "-Duser.home=" + str(sandbox), "-Dorg.basex.path=" + str(sandbox), "-cp", classpath]

def classpath(tree, extra=None):
    selected = [tree / "classes", tree / "basex-core/src/main/resources"]
    if extra is not None:
        selected.insert(0, extra)
    return ":".join(map(str, selected))

collation = "'http://basex.org/collation?lang=en;strength=primary'"
strings = "('a','B','A','b')"
array = "['a','B','A','b']"
queries = {
    "fn_default": (f"sort({strings})", "A,B,a,b"),
    "fn_no_key_explicit": (f"sort({strings},{collation})", "a,A,B,b"),
    "fn_custom_key_explicit": (f"sort({strings},{collation},data#1)", "a,A,B,b"),
    "array_no_key_explicit": (f"array:flatten(array:sort({array},{collation}))", "a,A,B,b"),
    "array_custom_key_explicit": (f"array:flatten(array:sort({array},{collation},data#1))", "a,A,B,b"),
    "fn_default_custom_key": ("sort((2,-2,1),(),abs#1)", "1,2,-2"),
}
targets = {"parent": (old, None), "historical": (new, None)}
targets.update({label: (new, base) for label, base in overlays.items()})
with (out / "公开接口行为-12-06.csv").open("w", newline="") as file:
    columns = ("version", "case", "query", "expected", "returncode", "observed", "error", "passed")
    writer = csv.DictWriter(file, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for label, (tree, extra) in targets.items():
        for key, (query, expected) in queries.items():
            expression = f"string-join({query} ! string(.), ',')"
            p = run(java_args(classpath(tree, extra)) + ["org.basex.BaseX", "-q", expression])
            error = next((line.strip() for line in p.stderr.splitlines() if "Exception" in line or line.startswith("[")), "")
            writer.writerow(dict(zip(columns, (label, key, expression, expected, p.returncode,
                                               p.stdout.strip(), error, p.returncode == 0 and p.stdout.strip() == expected))))

files = [
    "org/basex/query/func/fn/FnTest.java", "org/basex/query/func/ArrayModuleTest.java",
]
test_sources = new / "basex-core/src/test/java"
logs = {}
variants = ["0-old", "0-new", "gpt-3.5-turbo-0125", "gpt-4-0125-preview", "gpt-4-turbo-2024-04-09", "gpt-4o-2024-05-13"]
for variant in variants:
    for index, name in enumerate(files, 1):
        test_file = test_sources / name
        dest = root / f"test-{variant}-{index}"
        dest.mkdir(exist_ok=True)
        merged = dest / test_file.name
        archived = (root / f"{variant}-{index}.java").read_text().strip()
        original = test_file.read_text()
        pattern = r"@Test\s+public void sort\(\) \{.*?\n  \}"
        replaced, count = re.subn(pattern, lambda _: archived, original, count=1, flags=re.S)
        assert count == 1
        merged.write_text(replaced)
        cp = ":".join((classpath(new), junit, hamcrest, str(dest)))
        compiled = run(["javac", "--release", "8", "-encoding", "UTF-8", "-cp", cp,
                        "-sourcepath", str(test_sources), "-d", str(dest), str(merged), str(assets / "RunOne.java")])
        assert compiled.returncode == 0, compiled.stderr
        cls = name.removesuffix(".java").replace("/", ".")
        logs[(variant, index)] = {}
        for label in ("historical", *overlays):
            tree, extra = targets[label]
            active = ":".join((classpath(tree, extra), junit, hamcrest, str(dest)))
            tested = run(java_args(active) + ["RunOne", cls])
            logs[(variant, index)][label] = {"returncode": tested.returncode, "stdout": tested.stdout, "stderr": tested.stderr.replace(str(root), "<workspace>")}
rows = [{"variant": variant, "sample_number": index, "executions": runs}
        for (variant, index), runs in logs.items()]
(out / "存档测试执行-12-06.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
