"""Replay music moves and verify annotations using local Navidrome public endpoints."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import secrets
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import wave

import requests

TITLE = "Acceptance Tone"
ALBUM = "Acceptance Album"
PLAYLIST = "Acceptance Playlist"


def make_track(path):
    def chunk(tag, content):
        return tag + struct.pack("<I", len(content)) + content + (b"\0" if len(content) % 2 else b"")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(struct.pack("<16000h", *(int(5000 * math.sin(2 * math.pi * 440 * t / 16000))
                                                for t in range(16000))))
    tags = b"INFO" + b"".join(chunk(key, val.encode() + b"\0") for key, val in
                             [(b"INAM", TITLE), (b"IART", "Acceptance Artist"), (b"IPRD", ALBUM)])
    combined = buf.getvalue() + chunk(b"LIST", tags)
    path.write_bytes(combined[:4] + struct.pack("<I", len(combined) - 8) + combined[8:])


class Server:
    def __init__(self, binary, root, username, password):
        self.binary, self.root = binary, root
        self.username, self.password = username, password
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.http = requests.Session()
        self.http.trust_env = False

    def __enter__(self):
        settings = {
            "ND_ADDRESS": "127.0.0.1", "ND_PORT": str(self.port), "ND_MUSICFOLDER": str(self.root / "a"),
            "ND_DATAFOLDER": str(self.root / "state"), "ND_SCANSCHEDULE": "",
            "ND_SCANONSTARTUP": "false", "ND_SCANNER_SCANONSTARTUP": "false",
            "ND_SCANNER_WATCHERWAIT": "1h", "ND_LOGLEVEL": "info",
            "ND_ENABLETRANSCODINGCONFIG": "false", "ND_ENABLEEXTERNALSERVICES": "false",
            "ND_ENABLEINSIGHTSCOLLECTOR": "false",
        }
        self.log = tempfile.NamedTemporaryFile(mode="w+", dir=self.root)
        self.proc = subprocess.Popen([str(self.binary)], cwd=self.root, env={**os.environ, **settings},
                                     stdout=self.log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline and self.proc.poll() is None:
                try:
                    response = self.http.get(self.url + "/", timeout=1)
                    if response.ok:
                        return self
                except requests.RequestException:
                    pass
                time.sleep(0.2)
            raise RuntimeError(self.tail())
        except Exception:
            self.__exit__(None, None, None)
            raise

    def tail(self):
        return Path(self.log.name).read_text().replace(str(self.root), "<case>")[-5000:]

    def __exit__(self, *_):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.log.close()
        self.http.close()

    def auth(self, create):
        action = "createAdmin" if create else "login"
        response = self.http.post(f"{self.url}/auth/{action}",
                                  json={"username": self.username, "password": self.password}, timeout=8)
        response.raise_for_status()
        self.http.headers["X-ND-Authorization"] = f"Bearer {response.json()['token']}"

    def native(self, endpoint, data=None):
        if data is None:
            response = self.http.get(self.url + "/api/" + endpoint, timeout=8)
        else:
            response = self.http.post(self.url + "/api/" + endpoint, json=data, timeout=8)
        response.raise_for_status()
        return response.json()

    def sub(self, call, **options):
        salt = "fixed-local-subsonic"
        token = hashlib.md5((self.password + salt).encode()).hexdigest()
        response = self.http.get(f"{self.url}/rest/{call}.view", params={
            "u": self.username, "s": salt, "t": token, "v": "1.16.1", "c": "acceptance", "f": "json", **options,
        }, timeout=8)
        response.raise_for_status()
        root = response.json()["subsonic-response"]
        if root["status"] != "ok":
            raise RuntimeError(f"Subsonic {call}: {root.get('error')}")
        return root

    def wait_log(self, marker, previous=0):
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if Path(self.log.name).read_text().count(marker) > previous:
                return
            time.sleep(0.15)
        raise RuntimeError(self.tail())

    def scan(self):
        marker = "Manual scan complete"
        previous = Path(self.log.name).read_text().count(marker)
        self.sub("startScan", fullScan="true")
        self.wait_log(marker, previous)

    def song(self, **filters):
        return self.sub("search3", query=TITLE, songCount=10, **filters)["searchResult3"].get("song", [])

    def snapshot(self):
        def tracks(rows):
            return sorted([{"id": song["id"], "album_id": song.get("albumId"), "path": song.get("path"),
                            "rating": song.get("userRating", 0), "starred": bool(song.get("starred"))}
                           for song in rows], key=lambda row: row["id"])
        playlist = next(row for row in self.sub("getPlaylists")["playlists"]["playlist"] if row["name"] == PLAYLIST)
        entries = self.sub("getPlaylist", id=playlist["id"])["playlist"].get("entry", [])
        favorites = self.sub("getStarred2")["starred2"]
        folders = sorted((folder["id"], folder["name"]) for folder in
                         self.sub("getMusicFolders")["musicFolders"]["musicFolder"])
        return {"songs": tracks(self.song()), "playlist": tracks(entries), "favorite_tracks": tracks(favorites.get("song", [])),
                "favorite_albums": [album["id"] for album in favorites.get("album", [])],
                "folders": folders, "folder_tracks": {str(identifier): tracks(self.song(musicFolderId=identifier))
                                                       for identifier, _ in folders}}


def seed(server):
    time.sleep(2.5)  # Let any startup scan finish before creating state.
    server.auth(create=True)
    server.scan()
    songs = server.song()
    if len(songs) != 1:
        raise RuntimeError(f"Expected one generated track, observed {songs}, {server.tail()}")
    track = songs[0]
    server.sub("star", id=track["id"], albumId=track["albumId"])
    server.sub("setRating", id=track["id"], rating=4)
    server.sub("createPlaylist", name=PLAYLIST, songId=track["id"])
    return server.snapshot()


def run_case(old, new, origin, move):
    with tempfile.TemporaryDirectory(prefix="navidrome-case-") as temp:
        root = Path(temp)
        for folder in ("a", "b", "state"):
            (root / folder).mkdir()
        original = root / "a" / f"{TITLE}.wav"
        make_track(original)
        username, password = "research-local", secrets.token_hex(16)
        before_upgrade = None
        if origin == "upgrade":
            with Server(old, root, username, password) as server:
                before_upgrade = seed(server)
        with Server(new, root, username, password) as server:
            if before_upgrade is None:
                seed(server)
            else:
                time.sleep(2.5)
                server.auth(create=False)
                server.scan()
            after_start = server.snapshot()
            library = server.native("library", {"name": "Library B", "path": str(root / "b")})
            server.wait_log("Scan completed for new library")
            server.scan()
            pre_move = server.snapshot()
            if move == "within":
                (root / "a" / "moved").mkdir()
                shutil.move(original, root / "a" / "moved" / original.name)
            elif move == "cross":
                shutil.move(original, root / "b" / original.name)
            server.scan()
            after_move = server.snapshot()
            return {"origin": origin, "move": move, "added_id": library["id"],
                    "before_upgrade": before_upgrade, "after_start": after_start,
                    "pre_move": pre_move, "after_move": after_move}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("output", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--smoke", action="store_true")
    modes.add_argument("--legacy", action="store_true")
    args = parser.parse_args()
    if args.legacy:
        with tempfile.TemporaryDirectory(prefix="navidrome-old-") as temp:
            root = Path(temp)
            for name in ("a", "state"):
                (root / name).mkdir()
            music = root / "a"
            track = music / f"{TITLE}.wav"
            make_track(track)
            with Server(args.old.resolve(), root, "research-local", secrets.token_hex(16)) as server:
                before = seed(server)
                moved = music / "moved"
                moved.mkdir()
                shutil.move(track, moved / track.name)
                server.scan()
                after = server.snapshot()
                args.output.write_text(json.dumps({"before": before, "after": after}, indent=2) + "\n")
        return
    cases = [("fresh", "cross")] if args.smoke else [
        (origin, variant) for origin in ("fresh", "upgrade") for variant in ("none", "within", "cross")
    ]
    rows = []
    for origin, move in cases:
        print(origin, move, flush=True)
        rows.append(run_case(args.old.resolve(), args.new.resolve(), origin, move))
        args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
