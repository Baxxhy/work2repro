"""Bind isolated pytest/SG container outcomes to the actual clause and test."""

from dataclasses import asdict
from pathlib import Path
import os, subprocess, json
from .models import ClauseVerdict, BaseFailureTrace


class IsolatedRuntime:
    def __init__(self, run, sg=False):
        self.run = run
        self.sg = sg
        self.cache = {}

    def replay(self, code, w=None, observe=()):
        packet = {"code": code, "sg": self.sg, "w": asdict(w) if w else None}
        if observe:
            packet["observe"] = sorted(set(observe))
        if getattr(self, "interface_only", False):
            packet["interface_only"] = True
        key = json.dumps(packet, sort_keys=True)
        if key not in self.cache:
            self.cache[key] = self.run(packet)
        return self.cache[key]

    def failures(self, code, observe=()):
        data = self.replay(code, observe=observe)
        result = [
            BaseFailureTrace(
                "<collection>", "CollectionError", msg, reached_target=False
            )
            for msg in data.get("collection", [])
        ]
        for name, info in data.get("items", {}).items():
            if info[0] != "pass":
                events = data.get("observations", {}).get(name, [])
                event = events[0] if len(events) == 1 else {}
                result.append(
                    BaseFailureTrace(
                        name.split("[")[0],
                        "AssertionError" if info[0] == "reject" else info[0],
                        str(info[1:]),
                        observed_value_repr=event.get("value"),
                        reached_target=info[0] not in ("error", "skip"),
                        target_symbol=event.get("symbol", ""),
                        observable=event.get("channel", ""),
                        input_binding=event.get("binding"),
                    )
                )
        return result

    def evaluate_witnesses(self, code, witnesses):
        out = []
        for w in witnesses:
            data = self.replay(code, w)
            items = data.get("items", {})
            for name, info in items.items():
                val = {"pass": True, "reject": False}.get(info[0])
                flag = (
                    "over_constrained"
                    if w.kind == "y_plus" and val is False
                    else "weak_assertion"
                    if w.kind == "y_minus" and val is True
                    else None
                )
                out.append(
                    ClauseVerdict(
                        name, w.witness_id, w.kind, val, flag, str(info)[:220]
                    )
                )
            if not items or data.get("collection"):
                out.append(
                    ClauseVerdict(
                        "<collection>",
                        w.witness_id,
                        w.kind,
                        None,
                        None,
                        str(data.get("collection"))[:220],
                    )
                )
        return out


def docker_runtime(image, repository, sg=False):
    env = dict(os.environ, DOCKER_HOST="unix:///run/mutate-docker.sock")
    env.pop("DOCKER_CONTEXT", None)
    root = subprocess.check_output(
        ["docker", "info", "--format", "{{.DockerRootDir}}"], text=True, env=env
    ).strip()
    if root != "/root/lby-docker":
        raise RuntimeError("unexpected Docker root")
    repo = Path(repository).resolve(strict=True)
    if not repo.is_dir() or repo == Path("/"):
        raise ValueError("expected an isolated repository")

    def invoke(packet):
        cmd = [
            "docker",
            "run",
            "-i",
            "--rm",
            "--pull=never",
            "--network",
            "none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt",
            "no-new-privileges",
            "--tmpfs",
            "/tmp:rw,size=512m",
            "--memory=2g",
            "--pids-limit=128",
            "--cpus=1",
            "--user",
            "65534:65534",
            "-e",
            "HOME=/tmp",
            "-v",
            str(repo) + ":/app:ro",
            "-w",
            "/app",
            "--entrypoint",
            "python",
            image,
            "-B",
            "-c",
            Path(__file__).with_name("native.py").read_text(),
        ]
        raw = subprocess.check_output(
            cmd, env=env, input=json.dumps(packet), text=True, timeout=150
        )
        return json.loads(raw.strip().splitlines()[-1])

    return IsolatedRuntime(invoke, sg)
