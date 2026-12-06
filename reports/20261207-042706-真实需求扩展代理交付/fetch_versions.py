"""Fetch six pinned pure-Python project wheels and their legacy packaging dependency."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

VERSIONS = {
    "click": ("8.1.8", "8.2.0"),
    "packaging": ("21.3", "22.0"),
    "more-itertools": ("8.14.0", "10.6.0"),
    "pyparsing": ("3.1.4",),
}


def download(output):
    entries = []
    for name, versions in VERSIONS.items():
        for version in versions:
            with urlopen(f"https://pypi.org/pypi/{name}/{version}/json", timeout=20) as response:
                info = json.load(response)
            wheel = next(entry for entry in info["urls"]
                         if entry["filename"].endswith("none-any.whl"))
            with urlopen(wheel["url"], timeout=25) as response:
                data = response.read()
            sha = hashlib.sha256(data).hexdigest()
            assert sha == wheel["digests"]["sha256"]
            location = output / f"{name}-{version}"
            location.mkdir(exist_ok=True)
            with ZipFile(io.BytesIO(data)) as archive:
                archive.extractall(location)
            entries.append(dict(project=name, version=version, sha256=sha, url=wheel["url"]))
    return entries


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    print(json.dumps(download(p.parse_args().output), indent=2))
