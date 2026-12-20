#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset DOCKER_CONTEXT
export TZ=Asia/Shanghai DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
for mode in sg te; do
 name=bc1221-$mode
 if ! tmux -L blindcourt1221 has-session -t "$name" 2>/dev/null; then
  tmux -L blindcourt1221 new-session -d -s "$name" -c "$PWD" "exec env TZ=Asia/Shanghai .venv/bin/python -Bu run_lite.py $mode >> .$mode.log 2>&1"
 fi
done
tmux -L blindcourt1221 list-sessions
