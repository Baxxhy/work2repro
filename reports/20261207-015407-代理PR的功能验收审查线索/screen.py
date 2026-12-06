"""Screen public review metadata for comments about ordinary functional checks."""
from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

from pyarrow.parquet import ParquetFile

ROOT = Path(__file__).resolve().parent
TEST = re.compile(r"\b(?:test(?:s|ed|ing)?|coverage|assert(?:ion|ions|s)?|regression)\b", re.I)
GAP = re.compile(r"\b(?:should (?:also )?(?:check|test|cover|verify)|"
                 r"would (?:still )?pass|can (?:still )?pass|does(?:n't| not) (?:actually )?"
                 r"(?:test|cover|check|verify|assert|fail|exercise)|"
                 r"(?:missing|add) (?:a |another |an |one |the )?(?:test|case|assertion)|"
                 r"too (?:weak|broad|permissive)|no (?:test|assertion)|"
                 r"(?:only|just) (?:checks?|tests?|asserts?)|false positive)\b", re.I)
EXCLUDED = re.compile(r"\b(?:vulnerabilit\w*|exploits?|security|CVE|GHSA|XSS|injection|"
                      r"credentials?|authentication|authorization|sandbox|network|http|websocket|"
                      r"webhook|browser|stylesheet|frontend|css|tailwind|react|view component|"
                      r"API key|personal token|session cookie|workflow|deployment|markdown link|"
                      r"prompt injection)\b", re.I)
NONHUMAN = re.compile(r"(?:\[bot\]|-bot$|^bot-|^copilot$|^coderabbitai$|^chatgpt-codex-connector$|"
                      r"^claude$|^cursoragent$|^devin-ai$)", re.I)
TEST_PATH = re.compile(r"(?:^|[/_.-])(?:spec|test|tests|testing)(?:$|[/_.-])", re.I)


def fetch(path, fields):
    return ParquetFile(path).read(columns=fields).to_pylist()


def repo_from_url(url):
    pattern = r"(?:https://api\.github\.com/repos/|https://github\.com/)([^/]+/[^/]+)/(?:pulls?|issues)/(\d+)"
    found = re.search(pattern, url or "")
    return (found[1].lower(), int(found[2])) if found else None


def screen(source):
    prs = fetch(source / "pull_request.parquet", ("id", "title", "html_url", "agent", "merged_at", "user"))
    review_rows = fetch(source / "pr_reviews.parquet", ("id", "pr_id"))
    comments = fetch(source / "pr_review_comments.parquet",
                     ("id", "pull_request_review_id", "user", "user_type", "body", "diff_hunk",
                      "path", "pull_request_url", "created_at", "original_commit_id"))
    issues = fetch(source / "related_issue.parquet", ("pr_id", "issue_id"))
    issue_by_pr = {}
    for row in issues:
        issue_by_pr.setdefault(row["pr_id"], set()).add(row["issue_id"])
    by_id = {row["id"]: row for row in prs}
    by_url = {repo_from_url(row["html_url"]): row for row in prs}
    by_review = {r["id"]: r["pr_id"] for r in review_rows}
    counts = Counter(prs=len(prs), review_rows=len(review_rows), inline_comments=len(comments),
                     related_issue_rows=len(issues), related_issue_prs=len(issue_by_pr))
    capacity = {}
    for comment in comments:
        pr = by_id.get(by_review.get(comment["pull_request_review_id"]))
        url_pr = by_url.get(repo_from_url(comment["pull_request_url"]))
        if pr and url_pr and pr["id"] != url_pr["id"]:
            counts["conflicting_join"] += 1
            continue
        pr = pr or url_pr
        if not pr:
            counts["unjoined_comments"] += 1
            continue
        counts["joined_comments"] += 1
        user = comment["user"] or ""
        if comment["user_type"] != "User" or NONHUMAN.search(user) or user.lower() == (pr["user"] or "").lower():
            continue
        counts["independent_user_comments"] += 1
        message = comment["body"] or ""
        if not TEST.search(message) or not GAP.search(message):
            continue
        counts["test_gap_hits"] += 1
        if EXCLUDED.search(" ".join((message, comment["path"] or "", pr["title"] or ""))):
            continue
        counts["eligible_metadata_comments"] += 1
        comment_id = comment["id"]
        rank = sha256(f"ordinary-pr-test-review-20261207|{pr['id']}|{comment_id}".encode()).hexdigest()
        detail = {"pr_id": pr["id"], "comment_id": comment_id, "pr_url": pr["html_url"], "agent": pr["agent"],
                  "repo": repo_from_url(pr["html_url"])[0], "merged": bool(pr["merged_at"]),
                  "explicit_related_issue": pr["id"] in issue_by_pr,
                  "test_path": bool(TEST_PATH.search(comment["path"] or "")), "rank": rank}
        full = {**detail, "path": comment["path"], "wording": message, "title": pr["title"],
                "hunk": comment["diff_hunk"], "observed_commit": comment["original_commit_id"]}
        if pr["id"] not in capacity or rank < capacity[pr["id"]]["rank"]:
            capacity[pr["id"]] = full
    ordered = sorted(capacity.values(), key=lambda record: record["rank"])
    counts["candidate_prs"] = len(ordered)
    fields = ("pr_id", "comment_id", "pr_url", "agent", "repo", "merged", "explicit_related_issue", "test_path", "rank")
    with (ROOT / "候选PR顺序-12-07.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(ordered)
    (ROOT / "筛查分母-12-07.json").write_text(json.dumps(dict(counts), indent=2) + "\n")
    return ordered[:20]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("local_audit", type=Path)
    args = parser.parse_args()
    sample = screen(args.source)
    args.local_audit.write_text(json.dumps(sample, ensure_ascii=False, indent=2) + "\n")
    print((ROOT / "筛查分母-12-07.json").read_text())
    for i, row in enumerate(sample, 1):
        print(i, row["pr_url"], row["title"], row["path"])


if __name__ == "__main__":
    main()
