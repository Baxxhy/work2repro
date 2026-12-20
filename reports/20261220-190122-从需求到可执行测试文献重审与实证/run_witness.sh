#!/bin/bash
set -euo pipefail
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
docker run --network none --rm -i --pull=never --cap-drop=ALL --security-opt=no-new-privileges --cpus=1 --memory=1g --pids-limit=64 --read-only -w /tmp --entrypoint /opt/miniconda3/envs/testbed/bin/python sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307 -B -c "$(cat witness.py)"
