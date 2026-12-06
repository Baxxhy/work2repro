"""Check data-release task metadata and expected per-round artifacts without running them."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tomllib


def inventory(source):
    manifests = {}
    members = defaultdict(set)
    with subprocess.Popen(["zstd", "-dc", str(source)], stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            for member in archive:
                parts = PurePosixPath(member.name).parts
                if not member.isfile() or len(parts) < 3:
                    continue
                package, task, *path = parts
                assert package == "evocodebench_wotraj"
                relative = "/".join(path)
                assert relative not in members[task]
                members[task].add(relative)
                if path == ["task.toml"]:
                    manifests[task] = tomllib.loads(archive.extractfile(member).read().decode())
        assert process.wait() == 0

    all_labels = Counter()
    results = []
    for task, manifest in sorted(manifests.items()):
        steps = [r["name"] for r in manifest["steps"]]
        chain = manifest.get("metadata", {}).get("requirement_chain", {})
        changes = {row["step"]: row.get("change_types", []) for row in chain.get("steps", [])}
        for values in changes.values():
            all_labels.update(values)
        missing = [f"steps/{name}/{file}" for name in steps
                   for file in ("instruction.md", "solution/solve.sh", "tests/test.sh")
                   if f"steps/{name}/{file}" not in members[task]]
        if "environment/Dockerfile" not in members[task]:
            missing.append("environment/Dockerfile")
        results.append({"task": task, "rounds": len(steps), "missing_files": missing,
                        "available_change_labels": changes})
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"sha256": digest, "tasks": len(results), "rounds": sum(r["rounds"] for r in results),
            "metadata_change_labels": dict(all_labels), "inventory": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(inventory(args.source), indent=2))
