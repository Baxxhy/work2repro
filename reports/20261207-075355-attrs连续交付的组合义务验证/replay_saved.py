"""Repeat the fixed attrs probe on the official versions and saved edits."""
import argparse
import json
from pathlib import Path
import tempfile
import subprocess
import sys
from zipfile import ZipFile

from run import ROOT, VERSIONS, install, observe, reference

FOLDERS = ("base", "round1-reference", "round2-reference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel_directory", type=Path)
    parser.add_argument("--controls", action="store_true")
    args = parser.parse_args()
    paths = sorted((ROOT / "交付").glob("*/result.json"))
    records = [(path, json.loads(path.read_text())) for path in paths]
    records.sort(key=lambda item: (item[1]["stage"], item[1]["id"]))
    count = 0
    with tempfile.TemporaryDirectory(prefix="attrs-saved-replay-") as workspace:
        root = Path(workspace)
        for version, folder, expected in zip(VERSIONS, FOLDERS, reference()):
            wheel = next(args.wheel_directory.glob(f"attrs-{version}-*.whl"))
            with ZipFile(wheel) as archive:
                archive.extractall(root / folder)
            assert observe(root / folder) == {"observation": "observed", "results": expected}, version
        for path, record in records:
            if record["delivery"] not in ("captured", "invalid_edit"):
                continue
            destination = root / record["id"]
            try:
                install(root / record["parent"], destination, record["stage"], (path.parent / "reply.txt").read_text())
            except (ValueError, KeyError, SyntaxError, TypeError) as error:
                assert record["delivery"] == "invalid_edit" and record["error"] == type(error).__name__
            else:
                assert record["delivery"] == "captured"
                assert observe(destination) == record["runs"][0] == record["runs"][1], record["id"]
                count += 1
        if args.controls:
            subprocess.run([sys.executable, str(ROOT / "calibrate.py"), str(root)], check=True)
    print(f"三个官方版本及 {count} 个可重建的交付均与原验收记录一致，共核对 {len(records)} 份尝试。")


if __name__ == "__main__":
    main()
