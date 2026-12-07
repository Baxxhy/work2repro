import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import requests

project = Path("/root/Baxxhy/work2/benchmarks/SpecGuardBench")
bootstrap = project / ".bootstrap"
store = Path("/root/lby-docker/specguardbench-transfer")
repo = "libercoders/featurebench-specs_pytest-instance_2b74d6c4"
proxy = "http://127.0.0.1:7890"
os.environ.pop("DOCKER_CONTEXT", None)
os.environ["DOCKER_HOST"] = "unix:///run/mutate-docker.sock"
assert Path(subprocess.check_output(["docker", "info", "--format", "{{.DockerRootDir}}"], text=True).strip()).is_relative_to("/root/lby-docker")
manifest = json.loads((bootstrap / "manifests.json").read_text())[repo]
layer = max(manifest["layers"], key=lambda l: l["size"])
digest = layer["digest"].split(":")[1]
target = store / digest
part = target.with_suffix(".part")
session = requests.Session()
session.trust_env = False
session.proxies["https"] = proxy

def download():
    response = session.get("https://auth.docker.io/token", params={"service": "registry.docker.io", "scope": f"repository:{repo}:pull"}, timeout=20)
    response.raise_for_status()
    with session.get(f"https://registry-1.docker.io/v2/{repo}/blobs/sha256:{digest}", headers={"Authorization": "Bearer " + response.json()["token"]}, allow_redirects=False, stream=True, timeout=25) as r:
        assert r.status_code in (302, 307)
        url = r.headers["Location"]
    assert url.startswith("https://")
    cmd = ["aria2c", "--input-file=-", "--https-proxy="+proxy, "--no-conf", "--continue=true", "--file-allocation=none", "--auto-file-renaming=false", "--allow-overwrite=false", "--max-connection-per-server=8", "--split=8", "--min-split-size=16M", "--timeout=45", "--connect-timeout=15", "--max-tries=2", "--retry-wait=3", "--auto-save-interval=10", "--summary-interval=10", "--console-log-level=warn", "--enable-color=false", "--dir="+str(store), "--out="+part.name]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
        child.stdin.write(url+"\n  out="+part.name+"\n"); child.stdin.close()
        for line in child.stdout:
            for progress in re.findall(r'\[#\w+\s+[^\]\r\n]*?DL:[^\]\r\n]+\]', line):
                print(progress,flush=True)
        return child.wait()

if not target.exists():
    for attempt in range(5):
        try:
            if download() == 0:
                break
        except requests.RequestException as err:
            print("retry",type(err).__name__,flush=True)
        time.sleep(4)
    else:
        sys.exit("CDN transfer failed")
    with part.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == digest
    part.rename(target)
single = bootstrap / "pytest-import"
single.mkdir(exist_ok=True)
(single / "manifests.json").write_text(json.dumps({repo:manifest}))
shutil.copy2(bootstrap / "import_images.py",single / "import_images.py")
subprocess.run([sys.executable,str(single / "import_images.py")],check=True)
