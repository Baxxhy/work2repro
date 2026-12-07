"""Evaluate lexical and identifier-linked retrieval on identical source windows."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from math import log
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
WINDOW, STEP = 48, 24
LIMIT = 12
PAREN = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
DEFINITIONS = re.compile(
    r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|def)\s+([A-Za-z_]\w*)\s*\("
    r"|^\s*(?:static\s+)?[A-Za-z_][\w\s:*<>,&]+\s+([A-Za-z_]\w*)(?=\s*\([^;]*?\)\s*\{)"
)
WORDS = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
STOP = set("""a an the on in to of it by is use using must an and or for from into then that with once while
             should need may this its which can at when source task locate behaviour behavior implementation
             exposed verify continue must both tests check choose unknown function public expected appears
             actual output operation input give based valid still true false version next""".split())
KEYWORDS = {"if", "for", "while", "return", "switch", "match", "len", "assert", "sizeof", "Some", "None"}


@dataclass(frozen=True)
class Window:
    path: str
    start: int
    end: int
    text: str
    declarations: tuple
    calls: frozenset


def tokens(text):
    out = []
    for raw in WORDS.findall(text):
        for element in re.split(r"_+", CAMEL.sub("_", raw)):
            value = element.lower()
            if len(value) > 1 and value not in STOP:
                out.append(value)
    return out


def included(path):
    if any(part in {".git", "tests", "test", "benches", "fuzz", "docs", "vendor", "examples", "misc",
                    "bench", "scripts", "__pycache__"} for part in path.parts):
        return False
    if re.search(r"(?:^test|_test|tests\.)", path.name):
        return False
    return path.suffix in {".go", ".rs", ".py", ".c", ".cc", ".h"} or path.name == "Makefile"


def collect(root):
    files = sorted(path for path in root.rglob("*") if path.is_file() and included(path.relative_to(root)))
    windows = []
    digest = hashlib.sha256()
    for path in files:
        rel = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        try:
            content = raw.decode()
        except UnicodeDecodeError:
            continue
        digest.update((rel + "\0" + hashlib.sha256(raw).hexdigest() + "\n").encode())
        lines = content.splitlines()
        for pos in range(0, len(lines), STEP):
            end = min(len(lines), pos + WINDOW)
            excerpt = "\n".join(lines[pos:end])
            declarations = tuple(sorted({match.group(1) or match.group(2) for match in DEFINITIONS.finditer(excerpt)}
                                        - KEYWORDS))
            calls = frozenset(PAREN.findall(excerpt)) - KEYWORDS - set(declarations)
            if not excerpt.strip():
                continue
            windows.append(Window(rel, pos + 1, end, excerpt, declarations, calls))
            if end == len(lines):
                break
    return windows, {"files": len(files), "windows": len(windows), "index_content_sha256": digest.hexdigest()}


class Index:
    def __init__(self, windows):
        self.windows = windows
        self.docs = [Counter(tokens(chunk.path + "\n" + chunk.text)) for chunk in windows]
        self.size = [sum(count.values()) for count in self.docs]
        self.mean = sum(self.size) / len(windows)
        self.postings = defaultdict(list)
        for index, doc in enumerate(self.docs):
            for token, count in doc.items():
                self.postings[token].append((index, count))

    def score(self, query):
        values = [0.0] * len(self.windows)
        k, b = 1.2, 0.75
        for word in sorted(set(tokens(query))):
            occurrences = self.postings.get(word, ())
            idf = log(1 + (len(self.windows) - len(occurrences) + 0.5) / (len(occurrences) + 0.5))
            for idx, count in occurrences:
                values[idx] += idf * (count * (k + 1)) / (count + k * (1 - b + b * self.size[idx] / self.mean))
        return values

    def ranked(self, values):
        return sorted(range(len(values)), key=lambda i: (-values[i], self.windows[i].path, self.windows[i].start))


def fuse(index, components):
    result = [0.0] * len(index.windows)
    for values in components:
        for rank, i in enumerate(index.ranked(values)[:64], 1):
            if values[i] > 0:
                result[i] += 1 / (20 + rank)
    return result


def linked(index, base):
    definitions = defaultdict(list)
    callsites = defaultdict(list)
    for target, window in enumerate(index.windows):
        for symbol in window.declarations:
            definitions[symbol].append(target)
        for symbol in window.calls:
            callsites[symbol].append(target)
    extra = [0.0] * len(base)
    seeds = index.ranked(base)[:12]
    for seed in seeds:
        window = index.windows[seed]
        for names, registry in ((window.calls, definitions), (window.declarations, callsites)):
            for name in sorted(names):
                neighbors = registry.get(name, ())
                if not 1 <= len(neighbors) <= 8:
                    continue
                bonus = 0.45 * base[seed] / (len(neighbors) ** 0.5)
                for neighbor in neighbors:
                    if index.windows[neighbor].path != window.path:
                        extra[neighbor] = max(extra[neighbor], bonus)
    return [value + improvement for value, improvement in zip(base, extra)]


def snippets(index, values):
    accepted = []
    for pos in index.ranked(values):
        item = index.windows[pos]
        if any(item.path == prev.path and max(item.start, prev.start) <= min(item.end, prev.end) for prev in accepted):
            continue
        accepted.append(item)
        if len(accepted) == LIMIT:
            break
    return accepted


def run(roots, queries):
    indices, manifests = {}, {}
    rankings = {}
    for query in queries:
        name = query["tree"]
        if name not in indices:
            windows, manifests[name] = collect(Path(roots[name]))
            indices[name] = Index(windows)
        index = indices[name]
        whole = index.score(" ".join(query["parts"]))
        facets = fuse(index, [whole, *(index.score(part) for part in query["parts"])])
        conditions = {"bm25": whole, "facets": facets, "facets_links": linked(index, facets)}
        rankings[query["id"]] = {
            method: [{"path": w.path, "start": w.start, "end": w.end} for w in snippets(index, scores)]
            for method, scores in conditions.items()
        }
    return {"indices": manifests, "rankings": rankings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, help="JSON map from corpus names to local directories")
    args = parser.parse_args()
    roots = json.loads(args.roots.read_text())
    queries = json.loads((ROOT / "queries.json").read_text())
    result = run(roots, queries)
    (ROOT / "检索排序-12-07.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
