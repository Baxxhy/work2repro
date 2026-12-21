#!/bin/bash
set -eu
cd "$(dirname "$0")"
export DOCKER_HOST=unix:///run/mutate-docker.sock
unset DOCKER_CONTEXT
export PYTHONPATH="$PWD:$PWD/../.."
exec ../20261221-014145-*/.venv/bin/python -B "$@"
