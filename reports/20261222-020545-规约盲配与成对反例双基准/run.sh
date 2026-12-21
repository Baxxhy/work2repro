#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock TZ=Asia/Shanghai PYTHONDONTWRITEBYTECODE=1
export LEAN_BIN="${LEAN_BIN:-$PWD/.tools/lean-4.19.0-linux/bin/lean}"
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
"$LEAN_BIN" --version
sha256sum --quiet -c 源码冻结-12-22.sha256
mkdir -p .cache/restored .scores .runs
exec 8>.cache/lock
flock -n 8
for f in .cache/scoring.finished .cache/generation.finished;do
  if test -f "$f";then mv "$f" "$f.$(date +%s)";fi
done
python3 -u scoring.py >>.cache/score.log 2>&1 &
scorepid=$!
python3 -u run.py "${1:-8}" >>.cache/generate.log 2>&1 || { echo 'generation failed' >.cache/generation.finished; wait "$scorepid";exit 1; }
wait "$scorepid"
python3 status.py
