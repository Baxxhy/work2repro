"""Calibrate operational counterfactuals against the real release's public API."""
import argparse
import importlib.util
from itertools import product
import json
from pathlib import Path
import secrets
import shutil
import tempfile
import time

PREVIOUS = "20261206-222745-Navidrome多资料库状态回放"


def load_runner():
    path = Path(__file__).resolve().parent.parent / PREVIOUS / "replay.py"
    spec = importlib.util.spec_from_file_location("navidrome_replay", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def empty_seed(server, runner):
    time.sleep(2.5)
    server.auth(create=True)
    server.scan()
    assert len(server.song()) == 1
    server.sub("createPlaylist", name=runner.PLAYLIST)


def compact(before, after):
    track, = after["songs"]
    present, = [folder for folder, songs in after["folder_tracks"].items() if songs]
    previous_id, current_id = before["songs"][0]["album_id"], track["album_id"]
    favorites = after["favorite_albums"]
    return {
        "folder": "A" if present == "1" else "B",
        "song_count": len(after["songs"]),
        "track_starred": track["starred"],
        "rating": track["rating"],
        "playlist_has_track": any(entry["id"] == track["id"] for entry in after["playlist"]),
        "album_star_current": favorites == [current_id],
        "album_star_previous": previous_id in favorites,
        "album_star_none": not favorites,
        "album_id_changed": previous_id != current_id,
    }


def calibrate(runner, old, new, origin, seeded, move, intervention):
    with tempfile.TemporaryDirectory(prefix="navidrome-study-") as temp:
        root = Path(temp)
        for folder in ("a", "b", "state"):
            (root / folder).mkdir()
        file = root / "a" / f"{runner.TITLE}.wav"
        runner.make_track(file)
        user, password = "research-local", secrets.token_hex(16)

        def seed(server):
            if seeded:
                runner.seed(server)
            else:
                empty_seed(server, runner)

        if origin == "upgrade":
            with runner.Server(old, root, user, password) as server:
                seed(server)
        with runner.Server(new, root, user, password) as server:
            if origin == "fresh":
                seed(server)
            else:
                time.sleep(2.5)
                server.auth(create=False)
                server.scan()
            library = server.native("library", {"name": "Library B", "path": str(root / "b")})
            server.wait_log("Scan completed for new library")
            server.scan()
            before = server.snapshot()
            prior = compact(before, before)
            assert prior["folder"] == "A"
            assert prior["track_starred"] == prior["playlist_has_track"] == prior["album_star_current"] == seeded
            assert prior["rating"] == (4 if seeded else 0)
            assert library["id"] == "2"
            if move == "cross" and intervention != "no_cross":
                shutil.move(file, root / "b" / file.name)
            elif move == "within":
                target = root / "a" / "moved"
                target.mkdir()
                shutil.move(file, target / file.name)
            server.scan()
            if move == "cross" and seeded and intervention == "album_unstar":
                song, = server.song()
                server.sub("unstar", albumId=song["albumId"])
            return compact(before, server.snapshot())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    runner = load_runner()
    rows = []
    for origin, seeded, move in product(("fresh", "upgrade"), (False, True), ("none", "within", "cross")):
        variants = ["reference"]
        if move == "cross":
            variants.append("no_cross")
            if seeded:
                variants.append("album_unstar")
        for kind in variants:
            print(origin, seeded, move, kind, flush=True)
            observed = calibrate(runner, args.old.resolve(), args.new.resolve(), origin, seeded, move, kind)
            rows.append({"origin": origin, "seed_annotations": seeded, "move": move,
                         "intervention": kind, "observed": observed})
            args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
