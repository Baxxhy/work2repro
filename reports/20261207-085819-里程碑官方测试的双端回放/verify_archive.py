"""Check recorded hashes and key transitions independently of benchmark downloads."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify():
    for manifest in ROOT.rglob("*.sha256"):
        for line in manifest.read_text().splitlines():
            digest, filename = line.split(maxsplit=1)
            assert hashlib.sha256((manifest.parent / filename).read_bytes()).hexdigest() == digest, filename

    with (ROOT / "镜像标签与公开元数据对照-12-07.csv").open() as stream:
        assert [row["matches"] for row in csv.DictReader(stream)] == ["True", "True", "False", "False"]

    reference = json.loads((ROOT / "双端测试逐项结果-12-07.json").read_text())
    assert len(reference["carryover"]) == 9
    for record in reference["carryover"]:
        assert list(record.values())[1:] == ["FAILED", "ok", "ok", "ok"]
    assert sum(row["matches"] for row in reference["tests"] if row["category"] == "pass_to_pass") == 2180

    variants = json.loads((ROOT / "同环境版本对照-12-07.json").read_text())
    assert len(variants) == 5
    for record in variants.values():
        assert record["run"]["exit"] == 101
    for name in ("metadata-start", "metadata-end"):
        record = variants[name]
        assert not record["run"]["test_execution_usable"]
        assert set(record["previous_advancement"].values()) == {"unobservable"}
    for name in ("image-end", "simulated-nested-regression"):
        current = variants[name]["current_advancement"]
        assert len(current) == 10 and set(current.values()) == {"ok"}
    old = variants["simulated-nested-regression"]["previous_advancement"]
    assert list(old.values()).count("FAILED") == 6

    print("Verified: 4 source tags, 9 previous advances, 10 current advances, 6 induced failures, 2 unobservable builds.")


if __name__ == "__main__":
    verify()
