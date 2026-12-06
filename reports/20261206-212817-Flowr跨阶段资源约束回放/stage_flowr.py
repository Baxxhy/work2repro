"""Stage exactly the two rounds of Flowr used by this experiment from the fixed task archive."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tarfile

digest = "a13d0cb47574282372c59366217ac68d895ff49d1387c81098b058f739906184"
task = "evocodebench_wotraj/theme_d12_w1_automation_productivity_greenfield_implementation"
parts = ("instruction.md", "solution/solve.sh", "tests/test.sh")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    with args.archive.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == digest
    wanted = {f"{task}/steps/round-{i}/{part}": f"round{i}-{Path(part).name}"
              for i in (1, 2) for part in parts}
    args.target.mkdir(parents=True, exist_ok=True)
    seen = set()
    with subprocess.Popen(["zstd", "-dc", str(args.archive)], stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as stream:
            for member in stream:
                if member.name in wanted and member.isfile():
                    assert member.name not in seen
                    seen.add(member.name)
                    (args.target / wanted[member.name]).write_bytes(stream.extractfile(member).read())
        assert process.wait() == 0
    assert seen == wanted.keys()
