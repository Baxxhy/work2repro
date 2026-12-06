"""Select a stable functional change sampling frame from official GitHub releases."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PROJECTS = ("Textualize/rich", "arrow-py/arrow", "jazzband/tablib", "python-babel/babel",
            "pydantic/pydantic", "pola-rs/polars")
CUTOFF = date.fromisoformat("2026-10-01")
STABLE = re.compile(r"(?:py-|v)?\d+\.\d+(?:\.\d+)?$")
ISSUE = re.compile(r"#(\d+)|/(?:pull|issues)/(\d+)")
CANDIDATE = re.compile(r"\b(?:fix(?:es|ed)?|correct(?:s|ed)?|preserve[sd]?|handle[sd]?|support[sed]*|"
                       r"respect[sed]*|ensure[sd]?|allow[sed]*|avoid[sed]*|change[sd]?|retain[sed]*)\b", re.I)
EXCLUDED = re.compile(r"\b(?:CVE|GHSA|security|authentication|authorization|certificate|sandbox|secret|"
                      r"jailbreak|exploit|vulnerabilit\w*|injection|XSS|credential|cookies?)\b", re.I)


def published(repo):
    request = Request(f"https://api.github.com/repos/{repo}/releases?per_page=60",
                      headers={"User-Agent": "public-functional-testing-study",
                               "Accept": "application/vnd.github+json"})
    with urlopen(request, timeout=25) as response:
        data = json.load(response)
    rows = [r for r in data if not r["draft"] and not r["prerelease"] and STABLE.fullmatch(r["tag_name"])
            and r["published_at"] and date.fromisoformat(r["published_at"][:10]) < CUTOFF]
    return sorted(rows, key=lambda row: (row["published_at"], row["tag_name"]), reverse=True)[:6]


def stable_rank(repo, tag, issue):
    return sha256(f"requirements-validation-20261207|{repo}|{tag}|{issue}".encode()).hexdigest()


def candidates(repo, releases):
    results = {}
    for current, previous in zip(releases, releases[1:]):
        for paragraph in (current["body"] or "").splitlines():
            stripped = re.sub(r"^\s*[-*]\s+", "", paragraph).strip()
            if not stripped or not CANDIDATE.search(stripped) or EXCLUDED.search(stripped):
                continue
            issue = ISSUE.search(stripped)
            if issue is None:
                continue
            issue_id = issue[1] or issue[2]
            tag = current["tag_name"]
            row = {"repo": repo, "tag": tag, "previous": previous["tag_name"], "issue": issue_id,
                   "published_at": current["published_at"], "release_url": current["html_url"],
                   "url": f"https://github.com/{repo}/issues/{issue_id}", "seed_rank": stable_rank(repo, tag, issue_id)}
            results.setdefault(issue_id, row)
    return sorted(results.values(), key=lambda row: row["seed_rank"])


def main():
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=4) as pool:
        release_records = dict(zip(PROJECTS, pool.map(published, PROJECTS), strict=True))
    short_list = {}
    bounds = {}
    for repo, records in release_records.items():
        bounds[repo] = [{k: row[k] for k in ("tag_name", "published_at", "html_url", "id")} for row in records]
        short_list[repo] = candidates(repo, records)
        print(repo, len(records), len(short_list[repo]), [(r["tag"], r["previous"], r["issue"]) for r in short_list[repo][:8]])
    (ROOT / "取样版本范围-12-07.json").write_text(json.dumps(bounds, indent=2) + "\n")
    (ROOT / "候选顺序-12-07.json").write_text(json.dumps(short_list, indent=2) + "\n")


if __name__ == "__main__":
    main()
