"""Extract only the benchmark inputs needed by the local EventQ replay."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tarfile

EXPECTED = "a13d0cb47574282372c59366217ac68d895ff49d1387c81098b058f739906184"
PREFIX = "evocodebench_wotraj/theme_d5_w1_data_engineering_greenfield_implementation/steps"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("archive", type=Path)
parser.add_argument("target", type=Path)
args = parser.parse_args()
with args.archive.open("rb") as stream:
    assert hashlib.file_digest(stream, "sha256").hexdigest() == EXPECTED
wanted = {f"{PREFIX}/round-{i}/solution/solve.sh": f"r{i}.sh" for i in range(1, 11)}
wanted.update({f"{PREFIX}/round-{i}/tests/test.sh": f"r{i}-tests.sh" for i in (9, 10)})
args.target.mkdir(parents=True, exist_ok=True)
seen = set()
with subprocess.Popen(["zstd", "-dc", str(args.archive)], stdout=subprocess.PIPE) as process:
    with tarfile.open(fileobj=process.stdout, mode="r|") as stream:
        for member in stream:
            name = member.name
            if name in wanted and member.isfile():
                assert name not in seen
                seen.add(name)
                (args.target / wanted[name]).write_bytes(stream.extractfile(member).read())
    assert process.wait() == 0
assert seen == wanted.keys()
