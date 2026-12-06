"""Rebuild saved deliveries from the official wheel and replay the frozen probe."""
import argparse
import json
from pathlib import Path
import tempfile
import zipfile

from run import ROOT, TARGETS, baseline, install, observe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_wheel", type=Path)
    parser.add_argument("reference_wheel", type=Path)
    args = parser.parse_args()
    official = baseline()
    paths = sorted((ROOT / "交付").glob("*/result.json"))
    records = [(path, json.loads(path.read_text())) for path in paths]
    records.sort(key=lambda item: (item[1]["stage"], item[1]["id"]))
    with tempfile.TemporaryDirectory(prefix="click-options-replay-") as workspace:
        root = Path(workspace)
        for slot, wheel in enumerate((args.base_wheel, args.reference_wheel)):
            with zipfile.ZipFile(wheel) as file:
                folder = root / ("base" if slot == 0 else "reference")
                file.extractall(folder)
            assert observe(folder) == {"observation": "observed", "results": official[slot]}
        captured = 0
        for path, record in records:
            identifier, stage = record["id"], record["stage"]
            wide = identifier.endswith("-wide")
            if wide:
                TARGETS[2].update(TARGETS[1])
            elif stage == 2:
                for key in TARGETS[1]:
                    TARGETS[2].pop(key, None)
            if record["delivery"] not in ("captured", "invalid_replacement"):
                continue
            parent = "base" if stage == 1 else identifier.rsplit("-wide" if wide else "-s2-", 1)[0]
            try:
                install(root / parent, root / identifier, stage, (path.parent / "reply.txt").read_text())
            except (ValueError, KeyError, SyntaxError, TypeError) as error:
                assert record["delivery"] == "invalid_replacement"
                assert record["error"] == type(error).__name__
            else:
                assert record["delivery"] == "captured"
                assert observe(root / identifier) == record["runs"][0] == record["runs"][1], identifier
                captured += 1
    print(f"两份官方发行包已交叉验证。重建并匹配 {captured} 份实际运行的交付，归档尝试共 {len(records)} 份。")


if __name__ == "__main__":
    main()
