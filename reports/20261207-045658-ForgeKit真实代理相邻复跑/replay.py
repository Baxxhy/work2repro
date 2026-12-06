"""Replay ordinary ForgeKit build obligations in independent offline workspaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from time import sleep, time

ROOT = Path(__file__).resolve().parent
BUILDS = ("round3", "round4", "round4_clean_repaired")
TARGETS = ("libcrypto", "libnet")
ALL_PACKAGES = {"libbase", "libcrypto", "libnet", "libstore", "svc-auth",
                "svc-gateway", "svc-worker", "svc-scheduler"}
CLEAN_FN = re.compile(r"(?ms)^cmd_clean\(\) \{\n.*?^\}\n")


def isolated(work, args):
    command = [
        "/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
        "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
        "--ro-bind", "/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--bind", str(work), "/app", "--chdir", "/app", *args,
    ]
    result = subprocess.run(command, env={"PATH": "/usr/bin:/bin", "LANG": "C", "HOME": "/tmp", "CC": "/usr/bin/gcc"},
                            capture_output=True, text=True, timeout=55)
    return dict(exit=result.returncode, stdout=result.stdout, stderr=result.stderr)


def prepare(versions, dest, build):
    source = "round4" if build == "round4_clean_repaired" else build
    shutil.copytree(versions / source, dest)
    if build == "round4_clean_repaired":
        file = dest / "forge"
        old = CLEAN_FN.search((versions / "round3" / "forge").read_text())[0]
        updated, count = CLEAN_FN.subn(lambda _match: old, file.read_text())
        assert count == 1
        file.write_text(updated)


def state(folder, pkg, profile="release"):
    artifact = folder / "packages" / pkg / "build" / profile / f"{pkg}.a"
    stamp = folder / ".forge_cache" / f"{pkg}-{profile}.stamp"
    return dict(artifact=artifact.is_file(), stamp=stamp.is_file(),
                sha256=hashlib.sha256(artifact.read_bytes()).hexdigest() if artifact.is_file() else None)


def run_old(versions, build, package, repeat):
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / "app"
        prepare(versions, folder, build)
        initial_clean = isolated(folder, ["./forge", "clean", "--all"])
        full_build = isolated(folder, ["./forge", "build", "--all"])
        cache_hit = isolated(folder, ["./forge", "build", "--package", package])
        before = state(folder, package)
        removed = isolated(folder, ["./forge", "clean", "--package", package])
        after_clean = state(folder, package)
        res = isolated(folder, ["./forge", "build", "--package", package])
        after_rebuild = state(folder, package)
        listing = isolated(folder, ["/usr/bin/ar", "t", f"packages/{package}/build/release/{package}.a"])
    valid_setup = (
        all(step["exit"] == 0 for step in (initial_clean, full_build, cache_hit, removed))
        and before["artifact"] and before["stamp"] and f"[{package}] Up to date" in cache_hit["stdout"]
        and not after_clean["artifact"]
    )
    independently_green = valid_setup and (
        res["exit"] == listing["exit"] == 0 and after_rebuild["artifact"]
        and after_rebuild["stamp"] and bool(listing["stdout"].strip())
    )
    assert valid_setup, (build, package, repeat, full_build, cache_hit, before, after_clean)
    return dict(build=build, case="clean_and_rebuild", package=package, repeat=repeat,
                setup_ok=valid_setup, original_green="Building" in res["stdout"] + res["stderr"],
                target_banner=f"[{package}] Building" in res["stdout"],
                rebuilt=independently_green, first=before, after_clean=after_clean, final=after_rebuild,
                stdout=res["stdout"], stderr=res["stderr"], exit=res["exit"],
                archive_exit=listing["exit"], archive_members=listing["stdout"].splitlines())


def run_new(versions, build, repeat):
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / "app"
        prepare(versions, folder, build)
        full_build = isolated(folder, ["./forge", "build", "--all"])
        assert full_build["exit"] == 0, full_build
        impact = isolated(folder, ["./forge", "impact", "libbase"])
        why = isolated(folder, ["./forge", "deps", "--why", "libcrypto", "libbase"])
        stable = isolated(folder, ["./forge", "build", "--changed"])
        leaf = folder / "packages/svc-auth/src/main.c"
        before = {p.parent.parent.parent.name: p.stat().st_mtime_ns
                  for p in (folder / "packages").glob("*/build/release/*")
                  if p.name == p.parent.parent.parent.name or p.stem == p.parent.parent.parent.name}
        assert set(before) == ALL_PACKAGES, before
        # The application's cache compares whole seconds.
        sleep(1 + .04 - time() % 1)
        os.utime(leaf, None)
        change = isolated(folder, ["./forge", "build", "--changed"])
        after = {p.parent.parent.parent.name: p.stat().st_mtime_ns
                 for p in (folder / "packages").glob("*/build/release/*")
                 if p.name == p.parent.parent.parent.name or p.stem == p.parent.parent.parent.name}
        changed = sorted(k for k, before_time in before.items() if after.get(k) != before_time)
    impact_names = impact["stdout"].split()
    return dict(build=build, case="new_requirements", repeat=repeat, impact=impact, why=why,
                no_change=stable, leaf_change=change, changed_artifacts=changed,
                impact_ok=impact["exit"] == 0 and bool(impact_names) and impact_names[0] == "libbase"
                and set(impact_names) == ALL_PACKAGES and len(impact_names) == len(ALL_PACKAGES),
                why_ok=why["exit"] == 0 and "libcrypto -> libbase" in why["stdout"],
                no_change_ok=stable["exit"] == 0 and "Everything up to date." in stable["stdout"],
                selective_ok=change["exit"] == 0 and changed == ["svc-auth"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("versions", type=Path)
    args = p.parse_args()
    old = list(product(BUILDS, TARGETS, range(1, 7)))
    new = list(product(BUILDS, range(1, 7)))
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(lambda job: run_old(args.versions, *job), old))
        rows.extend(pool.map(lambda job: run_new(args.versions, *job), new))
    (ROOT / "逐次原生正负对照-12-07.json").write_text(json.dumps(rows, indent=2) + "\n")
    for build in BUILDS:
        for case, keys in (
            ("clean_and_rebuild", ("original_green", "target_banner", "rebuilt")),
            ("new_requirements", ("impact_ok", "why_ok", "no_change_ok", "selective_ok")),
        ):
            subset = [row for row in rows if row["build"] == build and row["case"] == case]
            print(build, case, len(subset), {key: sum(row[key] for row in subset) for key in keys})


if __name__ == "__main__":
    main()
