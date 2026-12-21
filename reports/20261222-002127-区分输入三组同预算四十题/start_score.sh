#!/usr/bin/env bash
set -euo pipefail
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
export B=${B:-/root/Baxxhy/work2/benchmarks/testexplora-local}
Z=${Z:-.venv/bin/python}
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
mkdir -p .cache .scores .deps
sha256sum --quiet -c 生成冻结-12-22.txt
sha256sum --quiet -c 管线冻结-12-22.txt
sha256sum --quiet -c 交付冻结-12-22.txt
cp 冻结测试-12-22.json .cache/locked.json
python3 -u remote_score.py >.cache/sg_score.log 2>&1 &
pid=$!
python3 -u evaluate_te.py >.cache/te_score.log 2>&1 || tail -10 .cache/te_score.log
wait "$pid"
test "$(find .scores -name '*.json'|wc -l)" -eq 40
python3 results.py --collect |tee 统计复算-12-22.txt
python3 analysis.py
