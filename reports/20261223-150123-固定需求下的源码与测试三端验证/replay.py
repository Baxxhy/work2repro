"""Replay TestExplora 1227-000 locally, against the two reviewed source snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

BASE = "c4fb7dedc6c83aa054a9c2856e92ec757c7595083279896f3201ad53cd3d216a"
PATCH = "e37a8a482360117488586b14ff966371f58edc08472d17d77ecce0238d31b590"
HERE = Path(__file__).resolve().parent
DIGEST = lambda b: hashlib.sha256(b).hexdigest()
# Identical call site, process environment and path on both sides. No database I/O.
PROBE = """
from pathlib import Path
import sys, json
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dj_database_url import config
cases = {'none': {'default': None}, 'omitted': {}, 'explicit': {'default':'sqlite:///chosen.db'}}
for name, kw in cases.items():
    y = config(env='TEST_DATABASE_URL', **kw)
    engine = y.get('ENGINE')
    filename = Path(y.get('NAME', '')).name
    print(json.dumps([name, y == {}, engine, filename]))
"""


def replay(root):
    row = json.loads((root/"data.json").read_text())[1227]
    patch = row["code_patch"].encode()
    assert row["repo"] == "jazzband/dj-database-url"
    with tarfile.open(root/"archives/1227.tar.gz") as tar:
        base = tar.extractfile("dj-database-url-"+row["base_commit"]+"/dj_database_url.py").read()
    if DIGEST(base) != BASE or DIGEST(patch) != PATCH:
        raise ValueError("Inputs differ from the reviewed snapshots")
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)/"dj_database_url.py"
        src.write_bytes(base)
        probe = Path(tmp)/"probe.py"
        probe.write_text(PROBE)
        for version in ["Base", "Head"]:
            if version == "Head":
                subprocess.run(["git","apply","--whitespace=nowarn","-"], cwd=tmp, input=patch, check=True)
            output = subprocess.check_output([sys.executable,"-IB",str(probe)], cwd=tmp, env={}, text=True)
            for line in output.splitlines():
                case, empty, engine, name = json.loads(line)
                expected = "chosen.db" if case == "explicit" else "db.sqlite3"
                results.append(dict(version=version, scenario=case, empty=empty, engine=engine, filename=name,
                                    old_accept=empty if case == "none" else None,
                                    clause_accept=engine=="django.db.backends.sqlite3" and name==expected,
                                    file_sha256=DIGEST(src.read_bytes())))
    return dict(task="1227-000", repo=row["repo"], base_commit=row["base_commit"],
                patch_sha256=PATCH, observations=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",nargs="?",type=Path,default=HERE.parents[1]/"benchmarks/testexplora-local")
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    data = replay(args.root.resolve())
    output = HERE/"单题交叉回放-12-23.json"
    if args.save:
        output.write_text(json.dumps(data, indent=2)+"\n")
    if json.loads(output.read_text()) != data:
        raise ValueError("Replay differs from archived outputs")
    for x in data["observations"]:
        print(x["version"], x["scenario"], x["engine"], x["filename"], x["old_accept"], x["clause_accept"])
