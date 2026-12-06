"""Run the released VeeReview signal extractor and module rule on the reviewed patch prefixes."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import re
import sys

from verify_reviewed_changes import commits, COMMIT, CONVEX_REVIEW_REVISION, GLARE_REVIEWED, GLARE_ADDED_TEST

PACKAGE_HASH = "6ec37d5e8d89a5374dfd9b93aa9e3b485d80fec5f468d241cd4ead96a97d97c6"
PACKAGE_PREFIX = "veereview-replication/core/"


def prefix_files(patch, through):
    hunks_by_path = {}
    for sha, commit in commits(patch).items():
        parts = re.split(r"(?m)^diff --git a/\S+ b/(\S+)\n", commit)
        for filename, hunk in zip(parts[1::2], parts[2::2], strict=True):
            hunks_by_path.setdefault(filename, []).append(hunk)
        if sha == through:
            return [{"filename": path, "patch": "\n".join(hunks)} for path, hunks in hunks_by_path.items()]
    raise ValueError(f"patch does not include {through}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("diffs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.archive.open("rb") as handle:
        assert sha256(handle.read()).hexdigest() == PACKAGE_HASH
    with ZipFile(args.archive) as archive:
        assert PACKAGE_PREFIX + "veereview/verify_rule.py" in archive.namelist()
    sys.path.insert(0, f"{args.archive}/{PACKAGE_PREFIX.rstrip('/')}")
    from veereview.signals import DEFAULT_TEST_FILE_RE, detect_signals
    from veereview.verify_rule import module_unit_verdict

    cases = (("convex", COMMIT), ("convex", CONVEX_REVIEW_REVISION),
             ("glaredb", GLARE_REVIEWED), ("glaredb", GLARE_ADDED_TEST))
    outputs = []
    for project, commit in cases:
        files = prefix_files(args.diffs / f"{project}-pr-patch", commit)
        for sql_extension in (False, True):
            test_file_re = DEFAULT_TEST_FILE_RE + (r"|\.slt$" if sql_extension else "")
            signal = detect_signals(files=files, pr_title="", pr_body="", check_runs=[], test_file_re=test_file_re)
            verdict = module_unit_verdict(build_present=bool(signal.changed_source_files),
                                          test_in_diff=signal.test_in_diff, preexisting_test_exists=False,
                                          changed_source_files=signal.changed_source_files,
                                          changed_test_files=signal.changed_test_files, context_available=False)
            outputs.append({"project": project, "commit": commit, "include_slt": sql_extension,
                            "detected_test_files": signal.changed_test_files,
                            "match_state": verdict.match_state.value, "score": verdict.score})
    args.output.write_text(json.dumps(outputs, indent=2) + "\n")


if __name__ == "__main__":
    main()
