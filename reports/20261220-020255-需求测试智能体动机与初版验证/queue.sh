#!/bin/bash
set -eu
cd "$(dirname "$0")"
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
tag=libercoders/featurebench-specs_pydantic-instance_78693714:latest
sha=sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307
while kill -0 "$(cat image.pid)" 2>/dev/null; do
 if test "$(docker image inspect "$tag" --format '{{.Id}}' 2>/dev/null || true)" = "$sha"; then break; fi
 sleep 45
done
test "$(docker image inspect "$tag" --format '{{.Id}}')" = "$sha"
for arm in direct formal review; do
 dir="$PWD-$arm"
 test ! -d "$dir/output"
 date -u
 echo "$arm"
 bash "$dir/launch.sh" > "$dir/run.log" 2>&1 || { echo "failed $arm"; exit 1; }
done
date -u
echo finished
