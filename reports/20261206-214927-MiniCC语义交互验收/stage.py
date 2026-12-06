"""Recover the verified MiniCC task subdirectory from the public archive."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import subprocess
import tarfile

hash_value = "a13d0cb47574282372c59366217ac68d895ff49d1387c81098b058f739906184"
prefix = "evocodebench_wotraj/theme_d1_w2_code_build_brownfield_modification/"
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("archive", type=Path)
parser.add_argument("directory", type=Path)
args = parser.parse_args()
with args.archive.open("rb") as stream:
    assert hashlib.file_digest(stream, "sha256").hexdigest() == hash_value
args.directory.mkdir()
with subprocess.Popen(["zstd", "-dc", str(args.archive)], stdout=subprocess.PIPE) as process:
    with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
        for member in archive:
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            relative = PurePosixPath(member.name.removeprefix(prefix))
            assert relative.parts and not relative.is_absolute() and ".." not in relative.parts
            output = args.directory.joinpath(*relative.parts)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(archive.extractfile(member).read())
    assert process.wait() == 0
assert (args.directory / "steps/round-8/solution/solve.sh").is_file()
