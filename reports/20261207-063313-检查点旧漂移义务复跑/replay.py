"""Rebuild the two DeepSeek checkpoints and vary only the one-step classification."""
import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import struct
from pathlib import Path
import tempfile


def read_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run_patch(cross, api, trace, step, work, sdk):
    raw = api.get(trace, step)
    match = re.search(r"(?ms)<<\s*'([A-Z]+)'\n(.*?)^\1$", raw)
    assert match, step
    cross.text_program(work, sdk, api, match[2])


def restore(cross, api, traces, work, sdk):
    list(cross.restore_deepseek(traces[:4], work, sdk, api))
    _, sixth, seventh, eighth = traces[4:]
    # At R6 step 43 the agent restored drift.go.orig, the R3 step 50 backup.
    # The recovered R3 and R4 drift.go are identical, so R5 edits are superseded.
    run_patch(cross, api, sixth, 44, work, sdk)
    cross.sed_only(sixth, 50, 0, work, sdk, api)
    run_patch(cross, api, seventh, 18, work, sdk)
    cross.sed_only(seventh, 23, 0, work, sdk, api)
    yield "round7"
    # R8 steps 11 and 13 both reported that their patterns did not match.
    run_patch(cross, api, eighth, 16, work, sdk)
    yield "round8"
    drift = work / "drift.go"
    source = drift.read_text()
    start = source.index("if numPairs == 1 {")
    end = source.index("} else {\n\t\t\tallEqual", start)
    assert 'convergence = "stable"' in source[start:end]
    drift.write_text(source[:start] + 'if numPairs == 1 {\n\t\t\tconvergence = "converging"\n\t\t' + source[end:])
    yield "round8-one-step"


def write_checkpoint(root, name, metadata, tensors):
    meta = json.dumps(metadata).encode()
    data = b"MLCK" + struct.pack("<III", 1, len(tensors), len(meta)) + meta
    for label, shape, values in tensors:
        label = label.encode()
        data += struct.pack("<I", len(label)) + label + struct.pack("<BI", 0, len(shape))
        data += struct.pack("<" + "I" * len(shape), *shape)
        data += struct.pack("<" + "f" * len(values), *values)
    data += hashlib.sha256(data).digest()
    (root / name).write_bytes(data)
    return name


def fixtures(root):
    current = [float(i) for i in range(1, 7)]
    old = []
    for i, increment in enumerate((0.5, 0.2, 0.05, 0)):
        old.append(write_checkpoint(root, f"drift_{i}.bin", {"name": f"epoch-{i}", "seed": 42},
                                    [("weights", [2, 3], current)]))
        current = [value + increment for value in current]
    mean, zero, mixed = [], [], []
    for i, (a, b, c) in enumerate(zip((0.0, 1.0, 1.5), (0.0, 0.8, 1.1), (0.0, 0.5, 1.0))):
        mean.append(write_checkpoint(root, f"stab_mean_{i}.bin", {"name": f"sm-snap-{i}"},
                                     [("w", [1], [(1.0, 1.8, 1.9)[i]])]))
        zero.append(write_checkpoint(root, f"zero_step_{i}.bin", {"name": f"zero-snap-{i}"},
                                     [("w", [1], [5.0])]))
        mixed.append(write_checkpoint(root, f"mixed_conv_{i}.bin", {"name": f"mixed-snap-{i}"},
                                      [(label, [1], [value]) for label, value in
                                       (("conv_a", a), ("conv_b", b), ("stable_t", c))]))
    equal = []
    for i, values in enumerate(([1.0, 2.0], [1.5, 2.5], [2.0, 3.0])):
        equal.append(write_checkpoint(root, f"step_eq_{i}.bin", {"name": f"eq-snap-{i}"},
                                      [("weights", [2], values)]))
    return {"two": old[:2], "four": old, "mean": mean, "zero": zero, "mixed": mixed, "equal": equal}


def observe(api, root, sdk, name, files):
    process = api.sandbox(root, sdk, ["/app/repro-verify", "drift-analysis", *files])
    api.check(process)
    result = json.loads(process.stdout)
    assert result["num_snapshots"] == len(files)
    assert result["num_analyzed_tensors"] == len(result["tensors"])
    assert all(len(t["step_changes"]) == len(files)-1 for t in result["tensors"])
    tensors = {t["name"]: t for t in result["tensors"]}
    return {"case": name, "exit": process.returncode, "overall": result["overall_convergence"], "tensors": tensors}


def main(args):
    api = read_module(args.api)
    cross = read_module(args.cross)
    traces = [(args.steps / f"round-{i}/agent/trajectory.json").read_bytes() for i in range(1, 9)]
    inputs, builds, results = {}, {}, []
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "source"
        work.mkdir()
        shutil.copy2(args.project / "environment/app_init/go.mod", work / "go.mod")
        for version in restore(cross, api, list(map(json.loads, traces)), work, args.sdk):
            built = api.sandbox(work, args.sdk, ["/go/bin/go", "build", "-trimpath", "-o", "repro-verify", "."])
            if built.returncode:
                print(version)
                for number, line in enumerate((work / "drift.go").read_text().splitlines(), 1):
                    if 150 <= number <= 221:
                        print(number, line)
            api.check(built)
            builds[version] = {file.name: sha(file.read_bytes()) for file in sorted(work.glob("*.go"))}
            for repeat in (1, 2, 3):
                with tempfile.TemporaryDirectory(dir=temp) as dest:
                    run_dir = Path(dest)
                    shutil.copy2(work / "repro-verify", run_dir)
                    cases = fixtures(run_dir)
                    for case, paths in cases.items():
                        hashes = [sha((run_dir / path).read_bytes()) for path in paths]
                        assert inputs.setdefault(case, hashes) == hashes
                        results.append(observe(api, run_dir, args.sdk, case, paths) | {"version": version, "repeat": repeat})
    args.output.write_text(json.dumps({"trajectory_sha256": list(map(sha, traces)), "builds": builds,
                                       "fixtures": inputs, "runs": results}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("project", "steps", "sdk", "api", "cross", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    for field in ("project", "steps", "sdk", "api", "cross"):
        setattr(args, field, getattr(args, field).resolve())
    main(args)
