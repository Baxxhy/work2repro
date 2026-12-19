def _bench_metadata(repo, commit, path, url):
    """Resolve official metadata at the requested Git object, independent of checkout HEAD."""
    import os, posixpath, re, subprocess
    from pathlib import Path
    from types import SimpleNamespace
    if re.fullmatch(r"[\w.-]+/[\w.-]+", repo) and re.fullmatch(r"[a-f0-9]{40}", commit or ""):
        source = Path.home() / "Baxxhy/BugReproduce/swe_repos" / repo.split("/")[-1]
        path = posixpath.normpath(path)
        if source.is_dir() and not path.startswith(("/", "../")):
            result = subprocess.run(["git","-C",str(source),"cat-file","blob",commit+":"+path],
                                    capture_output=True, timeout=180)
            if result.returncode == 0:
                return SimpleNamespace(status_code=200, text=result.stdout.decode("utf-8"))
            # Older Git reports a missing path as "Not a valid object name".
            tree = subprocess.run(["git","-C",str(source),"ls-tree","--name-only",commit,"--",path],
                                  capture_output=True, timeout=180)
            if tree.returncode == 0 and not tree.stdout.strip():
                return SimpleNamespace(status_code=404, text="")
    if os.environ.get("BRT_BENCH_OFFLINE") == "1":
        raise RuntimeError(f"Missing cached metadata {repo}@{commit}:{path}")
    import requests
    return requests.get(url, timeout=30)
