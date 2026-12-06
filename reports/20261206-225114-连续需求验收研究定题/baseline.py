"""Write matched, manually specified business workflows for replay calibration."""

import argparse
import json
from pathlib import Path


def call(endpoint, save=None, **params):
    step = {"op": "call", "name": endpoint, "params": params}
    if save:
        step["save"] = save
    return step


def expect(expr, expected, label):
    return {"op": "assert", "expr": expr, "expected": expected, "label": label}


def ref(expression):
    return {"ref": expression}


def plans():
    query = "Acceptance Tone"
    old = "old.searchResult3.song[0]"
    current = "current.searchResult3.song[0]"
    steps = [
        {"op": "start", "version": "old"},
        {"op": "scan"},
        call("search3", "old", query=query),
        call("star", id=ref(f"{old}.id"), albumId=ref(f"{old}.albumId")),
        call("setRating", id=ref(f"{old}.id"), rating=4),
        call("createPlaylist", name="Acceptance Playlist", songId=ref(f"{old}.id")),
        call("getPlaylists", "old_playlists"),
        {"op": "start", "version": "new"},
        {"op": "create_library", "save": "library"},
        {"op": "move"},
        {"op": "scan"},
        call("search3", "source", query=query, musicFolderId=1),
        call("search3", "current", query=query, musicFolderId=ref("library.id")),
        call("search3", "global", query=query),
        call("getStarred2", "favorites"),
        call("getPlaylist", "playlist", id=ref("old_playlists.playlists.playlist[0].id")),
    ]
    checks = [
        expect("length(not_null(source.searchResult3.song, `[]`))", 0, "source"),
        expect("length(not_null(current.searchResult3.song, `[]`))", 1, "target"),
        expect("length(not_null(global.searchResult3.song, `[]`))", 1, "unique"),
        expect("global.searchResult3.song[0].userRating", 4, "rating"),
        expect("length(not_null(favorites.starred2.song, `[]`))", 1, "song_star"),
        expect("favorites.starred2.song[0].id", ref("global.searchResult3.song[0].id"), "song_id"),
        expect("playlist.playlist.entry[0].id", ref("global.searchResult3.song[0].id"), "playlist"),
        expect("length(not_null(favorites.starred2.album, `[]`))", 1, "album_star"),
        expect("favorites.starred2.album[0].id", ref("global.searchResult3.song[0].albumId"), "album_id"),
    ]
    return {
        91: steps + checks,
        92: steps + [item for item in checks if item["label"] not in {"source", "target"}],
        93: steps + [item for item in checks if item["label"] not in {"album_star", "album_id"}],
        94: steps + [item if item["label"] != "album_id" else expect(
            item["expr"], ref(f"{old}.albumId"), "old_album_id") for item in checks],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for index, steps in plans().items():
        (args.output / f"pred-{index}.json").write_text(json.dumps({"steps": steps}, indent=2) + "\n")


if __name__ == "__main__":
    main()
