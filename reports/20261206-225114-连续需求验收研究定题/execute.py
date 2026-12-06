"""Execute constrained public-API workflows on isolated official release binaries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import secrets
import shutil
import tempfile
import time

import jmespath

PREV = "20261206-222745-Navidrome多资料库状态回放"
CALLS = {
    "search3", "star", "setRating", "createPlaylist", "getPlaylists", "getPlaylist",
    "getStarred2", "getMusicFolders", "getSong",
}
VARIANTS = ("reference", "no_move", "lost_album")
PARAMETERS = {
    "search3": {"query", "musicFolderId"}, "star": {"id", "albumId"},
    "setRating": {"id", "rating"}, "createPlaylist": {"name", "songId"},
    "getPlaylists": set(), "getPlaylist": {"id"}, "getStarred2": set(),
    "getMusicFolders": set(), "getSong": {"id"},
}


def load_runner():
    script = Path(__file__).resolve().parent.parent / PREV / "replay.py"
    spec = importlib.util.spec_from_file_location("navidrome_workflow_server", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def independent_view(server):
    songs = server.song()
    if len(songs) != 1:
        return {"has_one_song": False}
    song = songs[0]
    playlists = (server.sub("getPlaylists").get("playlists") or {}).get("playlist", [])
    favorites = server.sub("getStarred2").get("starred2") or {}
    in_playlist = any(any(item["id"] == song["id"] for item in
                          (server.sub("getPlaylist", id=entry["id"]).get("playlist") or {}).get("entry", []))
                      for entry in playlists)
    return {
        "has_one_song": True,
        "song_starred": bool(song.get("starred")),
        "album_starred": any(item["id"] == song["albumId"] for item in favorites.get("album", [])),
        "rating": song.get("userRating", 0),
        "in_playlist": in_playlist,
    }


def resolve(value, bindings):
    if isinstance(value, dict) and set(value) == {"ref"}:
        return jmespath.search(value["ref"], bindings)
    return value


def execute(plan, old, new, variant, runner):
    report = {"variant": variant, "steps": [], "assertions": [], "old_state": None,
              "after_move": None, "error": None}
    steps = plan["steps"]
    if not 1 <= len(steps) <= 40:
        report["error"] = {"type": "step_budget"}
        return report
    bindings = {}
    server = version = None
    started = set()
    prior_move = False
    intervention_applied = False
    library_id = None
    with tempfile.TemporaryDirectory(prefix="navidrome-workflow-") as directory, ExitStack() as stack:
        root = Path(directory)
        for folder in ("a", "b", "state"):
            (root / folder).mkdir()
        file = root / "a" / f"{runner.TITLE}.wav"
        runner.make_track(file)
        user, password = "research-local", secrets.token_hex(16)
        for i, step in enumerate(steps, 1):
            try:
                op = step["op"]
                report["steps"].append(op)
                if not started:
                    assert op == "start"
                if op == "start":
                    requested = step["version"]
                    assert requested in {"old", "new"} and requested not in started
                    assert not started or (version, requested) == ("old", "new")
                    if server is not None:
                        report["old_state"] = independent_view(server)
                        stack.close()
                    server = stack.enter_context(runner.Server(old if requested == "old" else new, root, user, password))
                    time.sleep(2.5)
                    server.auth(create=not started)
                    started.add(requested)
                    version = requested
                elif op == "scan":
                    server.scan()
                    if prior_move and version == "new" and not intervention_applied:
                        if variant == "lost_album":
                            matches = server.song()
                            if len(matches) == 1:
                                server.sub("unstar", albumId=matches[0]["albumId"])
                        visible = independent_view(server)
                        visible["present_in_b"] = library_id is not None and bool(server.song(musicFolderId=library_id))
                        visible["present_in_a"] = bool(server.song(musicFolderId=1))
                        report["after_move"] = visible
                        intervention_applied = True
                elif op == "create_library":
                    assert version == "new"
                    response = server.native("library", {"name": "Library B", "path": str(root / "b")})
                    server.wait_log("Scan completed for new library")
                    library_id = response["id"]
                    if "save" in step:
                        bindings[step["save"]] = response
                elif op == "move":
                    assert version == "new" and not prior_move
                    if variant != "no_move":
                        shutil.move(file, root / "b" / file.name)
                    prior_move = True
                elif op == "call":
                    name = step["name"]
                    assert name in CALLS
                    options = {k: resolve(v, bindings) for k, v in step.get("params", {}).items()}
                    assert options.keys() <= PARAMETERS[name], "undeclared call parameter"
                    assert all(value is not None for value in options.values()), "missing reference"
                    result = server.sub(name, **options)
                    if "save" in step:
                        bindings[step["save"]] = result
                elif op == "assert":
                    result = jmespath.search(step["expr"], bindings)
                    expected = resolve(step["expected"], bindings)
                    ok = json.dumps(result, sort_keys=True) == json.dumps(expected, sort_keys=True)
                    report["assertions"].append({"step": i, "after_move": intervention_applied,
                                                 "actual": result, "expected": expected, "passes": ok})
                else:
                    raise ValueError("unsupported operation")
            except Exception as error:
                report["error"] = {"step": i, "operation": step.get("op"), "type": type(error).__name__}
                if type(error) in {AssertionError, ValueError} and error.args:
                    report["error"]["reason"] = error.args[0]
                break
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    runner = load_runner()

    def replicate(prediction):
        index = int(prediction.stem.removeprefix("pred-"))
        plan = json.loads(prediction.read_text())
        results = []
        for variant in VARIANTS:
            print(index, variant, flush=True)
            run = execute(plan, args.old.resolve(), args.new.resolve(), variant, runner)
            results.append({"run": index, **run})
        return results

    rows = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for results in pool.map(replicate, sorted(args.input.glob("pred-*.json"))):
            rows.extend(results)
            args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
