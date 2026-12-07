"""Reuse the frozen no-tool generation driver with this experiment's prompts."""
import argparse
from pathlib import Path
import sys

from prepare import BLIND, BLIND_SHA, ROOT, git


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    source = git(args.repository, BLIND_SHA, BLIND, "generate.py")
    namespace = {"__name__": "archived_blind_driver", "__file__": str(Path(__file__).resolve())}
    exec(compile(source, "archived_blind_driver.py", "exec"), namespace)
    namespace["ROOT"] = ROOT
    sys.argv = [sys.argv[0], "--workers", str(args.workers)]
    namespace["main"]()


if __name__ == "__main__":
    main()
