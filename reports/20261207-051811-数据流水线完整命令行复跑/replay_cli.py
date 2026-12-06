"""Test authentic CLI behavior in clean and reused fixture directories."""
import argparse
import csv
from io import StringIO
import json
import hashlib
from pathlib import Path
import re
import shutil
import tempfile

from recover_cli import run

ROOT = Path(__file__).resolve().parent


def rows(path):
    if not path.is_file():
        return None
    return list(csv.reader(StringIO(path.read_text())))


def result_dict(proc):
    return dict(exit=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)


def ingest(work, compiler, binary):
    shutil.copy2(binary, work / "dpipe")
    proc = run(work, compiler, ["./dpipe", "ingest", "--input", "data.csv", "--schema",
                                "schema.json", "--output", "output.csv"])
    output = work / "output.csv"
    reject = work / "output.csv.rejected"
    checksum = work / "output.csv.sha256"
    contents = rows(output)
    rejected = rows(reject)
    return {**result_dict(proc), "ids": [r[0] for r in contents[1:]] if contents else None,
            "rejected": rejected, "reject_sha256": hashlib.sha256(reject.read_bytes()).hexdigest() if reject.is_file() else None,
            "checksum_ok": checksum.is_file() and output.is_file() and
            hashlib.sha256(output.read_bytes()).hexdigest() == checksum.read_text().strip()}


def drift(work, compiler, binary):
    shutil.copy2(binary, work / "dpipe")
    (work / "baseline.csv").write_text("age\n1\n2\n3\n4\n5\n")
    (work / "current.csv").write_text("name\nAlice\nBob\nCharlie\nDave\nEve\n")
    output = work / "drift.json"
    proc = run(work, compiler, ["./dpipe", "drift", "--baseline", "baseline.csv", "--current",
                               "current.csv", "--output", "drift.json"])
    data = json.loads(output.read_text()) if output.is_file() else None
    checks = data and (data["summary"]["total_drifts"], data["summary"]["schema_drifts"],
                       [(d["column"], d["drift_type"]) for d in data["drifts"]])
    return {**result_dict(proc), "observed": data,
            "validated": proc.returncode == 0 and checks == (2, 2, [("age", "column_removed"), ("name", "column_added")])}


def measure(root, compiler):
    fixture = (ROOT / "同一基础导入夹具-12-07.txt").read_text()
    inputs = dict(re.findall(r'(?ms)cat > "\$DIR/(data.csv|schema.json)" << \'EOF\'\n(.*?)^EOF$', fixture))
    assert set(inputs) == {"data.csv", "schema.json"}
    out = []
    x, y = [root / name / "dpipe" for name in ("round2", "round3")]
    for i in range(1, 7):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            warm, clean = Path(a), Path(b)
            for d in (warm, clean):
                for name, text in inputs.items():
                    (d / name).write_text(text)
            earlier = ingest(warm, compiler, x)
            no_previous = ingest(clean, compiler, y)
            with_previous = ingest(warm, compiler, y)
            assert earlier["exit"] == no_previous["exit"] == with_previous["exit"] == 0
            assert earlier["ids"] == ["1", "2", "3"] and len(earlier["rejected"]) == 3
            assert no_previous["ids"] == with_previous["ids"] == ["3", "1", "4", "2", "5"]
            assert no_previous["rejected"] is None and with_previous["rejected"] == earlier["rejected"]
            assert all(d["checksum_ok"] for d in (earlier, no_previous, with_previous))
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            early_new = drift(Path(a), compiler, x)
            later_new = drift(Path(b), compiler, y)
            assert not early_new["validated"] and later_new["validated"]
        out.append(dict(repeat=i, earlier=earlier, later_fresh=no_previous, later_reused=with_previous,
                        earlier_drift=early_new, later_drift=later_new))
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("versions", type=Path)
    cli.add_argument("go_root", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    results = measure(args.versions.resolve(), args.go_root.resolve())
    args.output.write_text(json.dumps(results, indent=2) + "\n")
