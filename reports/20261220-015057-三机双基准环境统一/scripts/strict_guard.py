"""Reject image drift before running benchmark code, even with a reused tag."""
import json
from pathlib import Path

def check_image(container, dataset, iid, manifest_path=None):
    path = manifest_path or Path.home() / "Baxxhy/BugReproduce/bench_preflight/bench_manifest.json"
    pinned = json.loads(path.read_text())["cases"][dataset].get(iid)
    if pinned is None:
        return
    actual = container.attrs.get("Image")
    if actual != pinned["image"]:
        raise RuntimeError(
            f"Benchmark image mismatch for {dataset}/{iid}. Expected {pinned['tag']} "
            f"at {pinned['image']}, found {actual}. Run bench_preflight/check.sh before retrying."
        )
