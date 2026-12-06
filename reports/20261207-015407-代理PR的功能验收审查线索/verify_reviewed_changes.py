"""Verify the two review trajectories against pinned source and public patch captures."""
from argparse import ArgumentParser
from pathlib import Path
import json
import re

from replay_callback import COMMENT, COMMIT

CONVEX_REVIEW_REVISION = "fb599bb06e68dbc28cc69edfdb69b48970f73776"
GLARE_REVIEWED = "13d3c695cb758955cedddf7bc0f2b3e7635b1dd2"
GLARE_ADDED_TEST = "633328b693359d4585e22b310c0bcf4929eab3e7"


def commits(path):
    patch = re.split(r"(?m)^From ([0-9a-f]{40}) Mon Sep 17 00:00:00 2001\n", path.read_text())
    return dict(zip(patch[1::2], patch[2::2], strict=True))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("sample", type=Path)
    args = parser.parse_args()
    rows = json.loads(args.sample.read_text())
    capture, = (row for row in rows if row["comment_id"] == COMMENT)
    body = "\n".join(line[1:] for line in capture["hunk"].splitlines() if line.startswith("+"))
    assert (args.source / "convex-commit-test").read_text().endswith(body.strip() + "\n")
    assert "await mod.finally" in (args.source / "convex-commit-src").read_text()
    convex = commits(args.source / "convex-pr-patch")
    assert list(convex).index(CONVEX_REVIEW_REVISION) == list(convex).index(COMMIT) + 1
    introduced = convex[CONVEX_REVIEW_REVISION]
    assert all(re.search(rf"(?m)^\+.*{name}\(", introduced)
               for name in ("customQuery", "customMutation", "customAction"))
    glare = commits(args.source / "glaredb-pr-patch")
    assert list(glare).index(GLARE_ADDED_TEST) == list(glare).index(GLARE_REVIEWED) + 1
    old = (args.source / "glaredb-commit-test").read_text()
    assert all(f"left('hello', {n})" in old for n in (-5, -3))
    assert "left('hello', -8)" not in old
    followup = glare[GLARE_ADDED_TEST]
    assert "+SELECT left('hello', -8);\n+----\n+(empty)" in followup
    assert re.findall(r"(?m)^diff --git a/(\S+) b/\S+$", followup) == [
        "slt/standard/functions/scalars/string/left.slt"]
    print("Convex review hunk matches the full pinned test; next patch invokes the product.")
    print("GlareDB reviewed SQL file lacks the requested input; next patch adds only its test.")


if __name__ == "__main__":
    main()
