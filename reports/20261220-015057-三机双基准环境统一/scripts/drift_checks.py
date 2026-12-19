# Check only the active installation. An unrelated checkout must not block this run.
import hashlib
import time
from functools import lru_cache

def _stamp(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

@lru_cache(maxsize=64)
def _file_hash(path, stamp):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    if _stamp(path) != stamp:
        raise RuntimeError(f"Benchmark file changed during preflight: {path}")
    return h.hexdigest()

@lru_cache(maxsize=2)
def _case_hashes(path, stamp):
    cases = {}
    for row in json.loads(path.read_text()):
        key = row["instance_id"]
        if key in cases:
            raise RuntimeError(f"Duplicate benchmark task {key} in {path}")
        cases[key] = {k: hashlib.sha256(row[k].encode()).hexdigest()
                      for k in ("base_commit", "test_patch", "patch")}
    if _stamp(path) != stamp:
        raise RuntimeError(f"Benchmark data changed during preflight: {path}")
    return cases

def _stable_read(loader, path):
    stamp = _stamp(path)
    # Multiple writes can share a filesystem clock tick. Never memoize fresh files.
    if time.time_ns() - stamp[-1] < 2_000_000_000:
        return loader.__wrapped__(path, stamp)
    return loader(path, stamp)

def _active_files(root, doc, module):
    rel = module.relative_to(root)
    if str(rel) not in doc["files"]:
        raise RuntimeError(f"Unregistered benchmark runtime {rel}. Check the selected checkout.")
    parent = rel.parent
    extra = set()
    if parent.name == "runtime":
        extra = {str(parent.parent / name) for name in (
            "scripts/official_generation_container.py", "evaluation/swtbench_runtime_compat.py")}
    for name, expected in doc["files"].items():
        if name.startswith(str(parent) + "/") or name in extra:
            p = root / name
            if not p.is_file() or _stable_read(_file_hash, p) != expected:
                raise RuntimeError(f"Benchmark file mismatch: {name}. Run bench_preflight/check.sh")

def _active_case(root, doc, dataset, iid, base_commit=None):
    rows = doc["cases"][dataset]
    if len(rows) != {"tdd": 449, "swt": 276}[dataset]:
        raise RuntimeError(f"Incomplete benchmark manifest: {dataset}")
    path = root / doc["datasets"][dataset]
    data = _stable_read(_case_hashes, path)
    if data.keys() != rows.keys():
        raise RuntimeError(f"Benchmark task list mismatch: {dataset}")
    if iid not in rows:
        return
    pinned = rows[iid]["hashes"]
    if data[iid] != pinned:
        raise RuntimeError(f"Benchmark data mismatch: {dataset}/{iid}. Run bench_preflight/check.sh")
    if base_commit is not None and hashlib.sha256(base_commit.encode()).hexdigest() != pinned["base_commit"]:
        raise RuntimeError(f"Benchmark request commit mismatch: {dataset}/{iid}")

def check_request(dataset, request):
    root = Path.home() / "Baxxhy/BugReproduce"
    doc = json.loads((root / "bench_preflight/bench_manifest.json").read_text())
    _active_case(root, doc, dataset, request["instance_id"], request["base_commit"])
