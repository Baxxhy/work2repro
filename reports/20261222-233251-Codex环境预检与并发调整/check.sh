set -eu
cd "$(dirname "$0")"
export G=/root/Baxxhy/work2/benchmarks/SpecGuardBench DOCKER_HOST=unix:///run/mutate-docker.sock
unset DOCKER_CONTEXT
export PYTHONPATH="$PWD:$G/.bootstrap/FeatureBench:$G/SC-align:$G"
"$G/.venv/bin/python" -m compileall -q .
"$G/.venv/bin/python" preflight.py
