"""Check visible location and user state independently across the two replay runs."""
import csv
import json
from pathlib import Path
import sys


def same_membership(snapshot, destination):
    return {key: [track["id"] for track in rows] for key, rows in snapshot["folder_tracks"].items()} == {
        key: [snapshot["songs"][0]["id"]] if key == destination else []
        for key in snapshot["folder_tracks"]
    }


def checks(row):
    pre, after = row["pre_move"], row["after_move"]
    assert len(pre["songs"]) == 1
    expected_folder = row["added_id"] if row["move"] == "cross" else "1"
    assert pre["songs"][0]["rating"] == 4 and pre["songs"][0]["starred"]
    assert [track["id"] for track in pre["playlist"]] == [pre["songs"][0]["id"]]
    assert pre["favorite_albums"] == [pre["songs"][0]["album_id"]]
    assert set(pre["folder_tracks"]) == {"1", row["added_id"]}
    assert same_membership(pre, "1")
    result = {"one_track": len(after["songs"]) == 1}
    if not result["one_track"]:
        return {**result, **dict.fromkeys(("folder", "stars", "rating", "playlist", "album_star"), False)}
    song = after["songs"][0]
    result.update({
        "folder": set(after["folder_tracks"]) == set(pre["folder_tracks"]) and same_membership(after, expected_folder),
        "stars": song["starred"] and [entry["id"] for entry in after["favorite_tracks"]] == [song["id"]],
        "rating": song["rating"] == 4,
        "playlist": [entry["id"] for entry in after["playlist"]] == [song["id"]],
        "album_star": after["favorite_albums"] == [song["album_id"]],
    })
    result["album_id_changed"] = song["album_id"] != pre["songs"][0]["album_id"]
    result["old_state_confirmed"] = row["before_upgrade"] is not None
    if row["before_upgrade"] is not None:
        prior = row["before_upgrade"]
        assert len(prior["songs"]) == 1 and prior["songs"][0]["starred"] and prior["songs"][0]["rating"] == 4
        assert len(prior["playlist"]) == 1 and len(prior["favorite_albums"]) == 1
    return result


def main():
    folder = Path(sys.argv[1])
    with (folder / "逐情形验收结果-12-06.csv").open("w", newline="") as stream:
        columns = ("repeat", "origin", "move", "one_track", "folder", "stars", "rating", "playlist",
                   "album_star", "album_id_changed", "old_state_confirmed")
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        outcomes = []
        for i in (1, 2):
            rows = json.loads((folder / f"公开接口观测-第{i}次-12-06.json").read_text())
            assert {(r["origin"], r["move"]) for r in rows} == {
                (origin, move) for origin in ("fresh", "upgrade") for move in ("none", "within", "cross")}
            mapped = {(r["origin"], r["move"]): checks(r) for r in rows}
            outcomes.append(mapped)
            for (origin, move), result in mapped.items():
                writer.writerow({"repeat": i, "origin": origin, "move": move, **result})
        assert outcomes[0] == outcomes[1], "Replays disagree; inspect the per-case table"
        print(f"Both runs agree on {len(outcomes[0])} cases")


if __name__ == "__main__":
    main()
