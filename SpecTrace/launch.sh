#!/bin/bash
set -euo pipefail
umask 077
export TZ=Asia/Shanghai DOCKER_HOST=unix:///run/mutate-docker.sock PYTHONDONTWRITEBYTECODE=1
unset DOCKER_CONTEXT
export HERE=$(cd "$(dirname "$0")" && pwd)
W=/root/Baxxhy/work2
export G=${G:-$W/benchmarks/SpecGuardBench}
P=$W/diagnostics/20261222-201100-DeepAgents需求关系与对抗验证
A=$W/diagnostics/20261222-233251-Codex环境预检与并发调整
export LUNA_CATALOG=${LUNA_CATALOG:-$P/.private/model.json} LANGSMITH_TRACING=false
export HF_HOME="$G/.bootstrap/huggingface" HF_HUB_OFFLINE=1 PYTHONPATH="$HERE:$A:$G/.bootstrap/FeatureBench:$G/SC-align:$G"
export LANGSITE="$P/.venv/lib/python3.12/site-packages"
cd "$G"
exec .venv/bin/python -u "$HERE/official.py" "$@"
