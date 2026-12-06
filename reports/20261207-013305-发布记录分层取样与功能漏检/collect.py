"""Select a stable functional change sampling frame from official GitHub releases."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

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
    rows = []
    for page in range(1, 7):
        request = Request(f"https://github.com/{repo}/releases?page={page}",
                          headers={"User-Agent": "public-functional-testing-study"})
        with urlopen(request, timeout=25) as response:
            soup = BeautifulSoup(response.read(), "html.parser")
        sections = soup.select("section[data-release-anchor]")
        if not sections:
            break
        for box in sections:
            link = box.select_one(f'a[href^="/{repo}/releases/tag/"]')
            when = box.select_one('relative-time[datetime]')
            body = box.select_one(".markdown-body")
            if link is None or when is None:
                continue
            tag = unquote(link["href"].split("/tag/", 1)[-1])
            when = when["datetime"]
            if not STABLE.fullmatch(tag) or date.fromisoformat(when[:10]) >= CUTOFF:
                continue
            paragraphs = []
            if body is not None:
                for item in body.select("li, p"):
                    if item.find(["ul", "ol"]):
                        continue
                    refs = [a["href"] for a in item.select("a[href]")
                            if f"{repo}/pull/" in a["href"] or f"{repo}/issues/" in a["href"]]
                    paragraphs.append(" ".join((item.get_text(" ", strip=True), *refs)))
            rows.append({"tag_name": tag, "published_at": when,
                         "html_url": "https://github.com" + link["href"],
                         "body": "\n".join(paragraphs), "id": box["data-release-anchor"]})
        if len(rows) >= 6:
            break
    rows = list({row["tag_name"]: row for row in rows}.values())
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
                   "url": f"https://github.com/{repo}/issues/{issue_id}", "release_excerpt": stripped[:240], "seed_rank": stable_rank(repo, tag, issue_id)}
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
