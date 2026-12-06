"""Contrast historical pathspec snapshots and a pinned tagged release with Git."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from replay import execute, git_expectations, PATHSPEC_RULES

PATHS = (
    "src/.cache/node_modules/pkg/deep/.env",
    ".pkg/node_modules/lib/.cache",
    ".pkg/node_modules/lib/.env",
    "node_modules/.bin/z.txt",
    "vendor/.cache/y.txt",
)
RELEASE = "v1.1.1"
REVISION = "ecf71a99ca739479d450b9830f43416ea0c519c7"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release_source", type=Path, help=f"extracted release archive for {REVISION}")
    args = parser.parse_args()
    cases = [{"path": path} for path in PATHS]
    before, after = execute("pathspec_144", cases)
    child = Path(__file__).with_name("replay.py")
    process = subprocess.check_output([sys.executable, child, "child", "pathspec_144",
                                       args.release_source.resolve()], input=json.dumps(cases), text=True)
    rows = [{"path": path, "prior_commit": old, "repaired_commit": fixed, "git_2_25_1": git,
             "newest_release": release} for path, old, fixed, git, release in
            zip(PATHS, before, after, git_expectations(PATHS), json.loads(process), strict=True)]
    print(json.dumps({"release": RELEASE, "release_sha": REVISION, "literal_rules": list(PATHSPEC_RULES),
                      "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
