"""Recover public commit messages for same-file chains in a pinned benchmark."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import html
import json
import re

import pyarrow.parquet as pq
import requests


def build_manifest(parquet):
    columns = ["project_name", "git_clone_url", "rev1", "rev2", "test_file"]
    rows = pq.read_table(parquet, columns=columns).to_pylist()
    by_origin = defaultdict(list)
    for row in rows:
        by_origin[row["project_name"], row["rev1"]].append(row)
    chains = defaultdict(set)
    for before in rows:
        project = before["project_name"]
        for after in by_origin[project, before["rev2"]]:
            if before["test_file"] == after["test_file"]:
                repo = before["git_clone_url"].removesuffix(".git")
                assert re.fullmatch(r"https://github.com/[\w.-]+/[\w.-]+", repo)
                shas = (before["rev1"], before["rev2"], after["rev2"])
                assert all(re.fullmatch(r"[a-f0-9]{40}", sha) for sha in shas)
                chains[(project, repo, *shas)].add(before["test_file"])
    return sorted(chains.items())


def read_commit(key):
    repo, sha = key
    try:
        response = requests.get(f"{repo}/commit/{sha}", timeout=(5, 15))
    except requests.RequestException as error:
        return key, {"status": type(error).__name__}
    if not response.ok:
        return key, {"status": response.status_code}
    title = re.search(r"<title>(.*?)</title>", response.text, re.DOTALL)
    parents = re.search(r'"parents":(\[[^\]]*\])', response.text)
    oid = re.search(r'"oid":"([0-9a-f]{40})"', response.text)
    if not (title and parents and oid and oid.group(1) == sha):
        return key, {"status": "unrecognized-page"}
    subject = html.unescape(title.group(1)).strip().rsplit(" · ", 2)[0]
    return key, {"status": "verified", "subject": subject, "parents": json.loads(parents.group(1))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = build_manifest(args.parquet)
    keys = sorted({(repo, sha) for (_, repo, _, mid, latest), _ in manifest for sha in (mid, latest)})
    with ThreadPoolExecutor(max_workers=5) as pool:
        facts = dict(pool.map(read_commit, keys))
    with args.output.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["project", "repo", "old", "mid", "new", "same_file_count",
                         "mid_status", "new_status", "old_is_mid_parent", "mid_is_new_parent",
                         "mid_subject", "new_subject"])
        for (project, repo, old, mid, latest), files in manifest:
            first, second = facts[(repo, mid)], facts[(repo, latest)]
            writer.writerow([project, repo, old, mid, latest, len(files),
                             first["status"], second["status"],
                             old in first["parents"] if "parents" in first else "",
                             mid in second["parents"] if "parents" in second else "",
                             first.get("subject", ""), second.get("subject", "")])
