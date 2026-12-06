"""Fetch versioned Ruff Linux wheels with SHA-256 verification against PyPI metadata."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

VERSIONS = ("0.8.6", "0.9.0", "0.9.1", "0.9.2")


def fetch(output):
    packages = []
    for version in VERSIONS:
        endpoint = f"https://pypi.org/pypi/ruff/{version}/json"
        with urlopen(endpoint, timeout=25) as response:
            entries = json.load(response)["urls"]
        item = next(entry for entry in entries if "manylinux_2_17_x86_64" in entry["filename"])
        with urlopen(item["url"], timeout=45) as response:
            raw = response.read()
        expected = item["digests"]["sha256"]
        assert hashlib.sha256(raw).hexdigest() == expected
        directory = output / version
        directory.mkdir(exist_ok=True)
        wheel = directory / item["filename"]
        wheel.write_bytes(raw)
        with ZipFile(wheel) as z:
            executable = next(x for x in z.namelist() if x.endswith("/scripts/ruff"))
            target = directory / "ruff"
            target.write_bytes(z.read(executable))
            target.chmod(0o755)
        packages.append((version, expected, item["url"]))
    return packages


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    for row in fetch(parser.parse_args().output):
        print(*row, sep="\t")
