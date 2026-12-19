"""Host-scoped Docker and testbed preflight. No image pull or container cleanup."""
import os
import shlex
from pathlib import Path
HOST = "unix:///run/mutate-docker.sock"
ROOT = "/root/lby-docker"

def bind():
    os.environ.pop("DOCKER_CONTEXT", None)
    os.environ["DOCKER_HOST"] = HOST
    import docker
    client = docker.from_env(timeout=180)
    try:
        path = client.info()["DockerRootDir"]
        if path != ROOT:
            raise RuntimeError(f"Unexpected DockerRootDir {path!r}, expected {ROOT!r}")
    finally:
        client.close()

def verify(container, request):
    iid = request["instance_id"]
    repo = request["repo"]
    mod = repo.rsplit("/",1)[-1].replace("scikit-learn", "sklearn")
    if not mod.isidentifier():
        raise RuntimeError("Unsupported benchmark project " + repo)
    code = "import " + mod + " as project;print(project.__file__)"
    if mod == "pytest":
        code += ";assert int(project.__version__.split('.')[0])>=2, project.__version__"
    if mod == "sphinx":
        code += ";import roman"
    if iid == "django__django-17087":
        code += ";import psycopg2"
    command = ("source /opt/miniconda3/bin/activate testbed && cd /testbed && "
               "export LC_ALL=C.UTF-8 LANG=C.UTF-8 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 && "
               'test "$(git rev-parse HEAD)" = ' + shlex.quote(request["base_commit"]) + " && ")
    if mod in ("matplotlib","xarray"):
        command += "timeout 300 git status -uno --porcelain >/dev/null && "
    command += "timeout 420 python -c " + shlex.quote(code)
    rc, out = container.exec_run(["bash","-c",command])
    if rc:
        raise RuntimeError(f"Testbed preflight {iid} failed rc={rc} at {request['base_commit']}: {out[-800:]!r}")


"""Reject image drift before running benchmark code, even with a reused tag."""
import json
from pathlib import Path

def check_image(container, dataset, iid, manifest_path=None):
    path = manifest_path or Path.home() / "Baxxhy/BugReproduce/bench_preflight/bench_manifest.json"
    pinned = json.loads(path.read_text())["cases"][dataset].get(iid)
    if pinned is None:
        return
    actual = container.attrs.get("Image")
    if actual != pinned["image"]:
        raise RuntimeError(
            f"Benchmark image mismatch for {dataset}/{iid}. Expected {pinned['tag']} "
            f"at {pinned['image']}, found {actual}. Run bench_preflight/check.sh before retrying."
        )
