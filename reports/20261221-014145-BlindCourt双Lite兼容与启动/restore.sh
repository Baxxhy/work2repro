#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
for n in $(seq 1 480); do
 if ! kill -0 591925 2>/dev/null && ! kill -0 593051 2>/dev/null; then break; fi
 sleep 15
done
if ! kill -0 591925 2>/dev/null; then python3 -B images.py; fi
if ! kill -0 593051 2>/dev/null; then bash skimage.sh; fi
python3 -B - <<'PY'
from sgbase import *
for img in set(images[k.rsplit('_',1)[0]] for k in read('sgpublic.json')):
 assert sp.check_output(['docker','image','inspect',img,'--format','{{.Id}}'],text=True).strip()==read('../.bootstrap/manifests.json')[img]['config']['digest']
 print('OK',img)
PY
