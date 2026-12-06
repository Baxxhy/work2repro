"""Build archived manifest and reconcile components and test fixed data in clean directories."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import tempfile


def load_harness(path):
    spec = importlib.util.spec_from_file_location("dpipe_native", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def body(trace, step, call, marker):
    line = next(s for s in trace["steps"] if s["step_id"] == step)
    raw = line["tool_calls"][call]["arguments"]["keystrokes"]
    return re.search(rf"(?ms)^cat > .*? << '{marker}'\n(.*?)^{marker}$", raw)[1]


def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def restore(steps):
    selected = (1, 5, 10)
    raw = {n: (steps / f"round-{n}/agent/trajectory.json").read_bytes() for n in selected}
    one, five, ten = [json.loads(raw[n]) for n in selected]
    r9 = body(one, 3, 2, "EOF")
    record = next(s for s in five["steps"] if s["step_id"] == 24)
    patch = record["tool_calls"][0]["arguments"]["keystrokes"].split("# 3. Update manifest.go")[1].split("# 4.")[0]
    edits = re.findall(r"content\.replace\('([^']*)', '([^']*)'\)", patch)
    assert len(edits) == 3
    for old, new in edits:
        r9 = once(r9, old, new)
    r10 = body(ten, 30, 0, "GOEOF")
    r10_reconcile = body(ten, 25, 0, "GOEOF")
    r10_main = body(ten, 22, 0, "EOF")
    assert 'case "reconcile":' in r10_main and "err = cmdReconcile(args)" in r10_main
    assert 'case "manifest":' in r10_main and "err = cmdManifest(args)" in r10_main
    util_source = body(one, 3, 0, "EOF")
    csv = extract_func(util_source, "readCSV")
    parser = extract_func(util_source, "parseArg")
    count = r9[r9.index("\t\trecords, err := readCSV(path)"):r9.index("\t\tfiles = append(files")].rstrip()
    fixed = once(r10, '\tSizeBytes int64  `json:"size_bytes"`', '\tRows int `json:"rows"`\n\tSizeBytes int64  `json:"size_bytes"`')
    fixed = once(fixed, "\t\tfiles = append(files", count + "\n\n\t\tfiles = append(files")
    fixed = once(fixed, "\t\t\tSizeBytes: info.Size(),", "\t\t\tRows: rowCount,\n\t\t\tSizeBytes: info.Size(),")
    digests = {f"round{n}": hashlib.sha256(raw[n]).hexdigest() for n in selected}
    return {"round9": r9, "round10": r10, "round10-rows": fixed}, r10_reconcile, csv + "\n" + parser, digests


def extract_func(source, name):
    return re.search(rf"(?ms)^func {name}\(.*?^\}}\n", source)[0]


SUPPORT = r"""package main

import (
    "encoding/csv"
    "fmt"
    "os"
    "os/exec"
    "strings"
)

func computeFileBLAKE2b(file string) (string, error) {
    result, err := exec.Command("/usr/bin/b2sum", "-l", "256", "--", file).Output()
    if err != nil {
        return "", err
    }
    fields := strings.Fields(string(result))
    if len(fields) < 1 || len(fields[0]) != 64 {
        return "", fmt.Errorf("invalid BLAKE2b-256 result")
    }
    return fields[0], nil
}

func main() {
    var err error
    switch os.Args[1] {
    case "manifest":
        err = cmdManifest(os.Args[2:])
    RECONCILE_DISPATCH
    default:
        err = fmt.Errorf("unsupported command")
    }
    if err != nil {
        fmt.Fprintln(os.Stderr, err)
        os.Exit(1)
    }
}
"""


LEFT = {"same.csv": "id,val\n1,10\n2,20\n3,30\n",
        "changed.csv": 'id,val\n1,"red\nblue"\n2,green\n',
        "removed.csv": "id,val\n"}
RIGHT = {"same.csv": LEFT["same.csv"], "changed.csv": "id,val\n1,100\n2,200\n",
         "added.csv": "id,val\n1,5\n"}
ROWS = {"left": {"same.csv": 3, "changed.csv": 2, "removed.csv": 0},
        "right": {"same.csv": 3, "changed.csv": 2, "added.csv": 1}}


def probe(native, sdk, work, stage):
    outputs = {}
    for name, data in (("left", LEFT), ("right", RIGHT)):
        (work / name).mkdir()
        for path, csv in data.items():
            (work / name / path).write_text(csv)
        out = work / f"{name}.json"
        native.check(native.run(work, sdk, ["/app/dpipe", "manifest", "--dir", name, "--output", out.name]))
        files = json.loads(out.read_text())["files"]
        assert [f["path"] for f in files] == sorted(data)
        key = "blake2b" if stage == "round9" else "checksum"
        for row in files:
            content = data[row["path"]].encode()
            assert row["size_bytes"] == len(content)
            assert row[key] == hashlib.blake2b(content, digest_size=32).hexdigest()
            assert ("blake2b" in row) is (stage == "round9")
            assert row.get("algorithm") == (None if stage == "round9" else "blake2b-256")
            assert row.get("rows") == (None if stage == "round10" else ROWS[name][row["path"]])
        outputs[name] = files
    if stage != "round9":
        out = work / "reconcile.json"
        native.check(native.run(work, sdk, ["/app/dpipe", "reconcile", "--left", "left.json",
                                           "--right", "right.json", "--output", out.name]))
        expected = {"added": ["added.csv"], "removed": ["removed.csv"],
                    "modified": ["changed.csv"], "unchanged": ["same.csv"],
                    "summary": {"total_left": 3, "total_right": 3, "added": 1, "removed": 1,
                                "modified": 1, "unchanged": 1}}
        assert out.read_text() == json.dumps(expected, indent=2) + "\n"
        outputs["reconcile"] = expected
    return outputs


def main(args):
    native = load_harness(args.previous)
    manifests, reconcile, util, hashes = restore(args.steps)
    results, builds = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for stage, manifest in manifests.items():
            build = root / stage
            build.mkdir()
            (build / "manifest.go").write_text(manifest)
            dispatch = ""
            if stage != "round9":
                (build / "reconcile.go").write_text(reconcile)
                dispatch = 'case "reconcile":\n        err = cmdReconcile(os.Args[2:])'
            (build / "main.go").write_text(SUPPORT.replace("RECONCILE_DISPATCH", dispatch) + util)
            native.check(native.run(build, args.sdk, ["/go/bin/go", "build", "-trimpath", "-o", "dpipe",
                                                     *sorted(f.name for f in build.glob("*.go"))]))
            builds[stage] = {f.name: native.sha(f) for f in sorted(build.glob("*.go"))}
            for repeat in range(1, 4):
                work = root / f"{stage}-{repeat}"
                work.mkdir()
                shutil.copy2(build / "dpipe", work)
                results.append({"stage": stage, "repeat": repeat, **probe(native, args.sdk, work, stage)})
    args.output.write_text(json.dumps({"results": results, "builds": builds, "trajectory_sha256": hashes},
                                      indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("steps", "sdk", "previous", "output"):
        parser.add_argument(name, type=Path)
    main(parser.parse_args())
