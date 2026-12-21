#!/usr/bin/env bash
set -euo pipefail
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
export B=${B:-/root/Baxxhy/work2/benchmarks/testexplora-local}
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
for f in 生成冻结 求解冻结 公开输入摘要 管线冻结 交付冻结;do sha256sum --quiet -c "$f-12-22.txt";done
mkdir -p .cache .scores
cp 冻结测试-12-22.json .cache/locked.json
python3 -u remote_score.py >.cache/sg.log 2>&1 &
pid=$!
python3 -u restore_env.py >.cache/te.log 2>&1 || { tail -6 .cache/te.log; wait "$pid";exit 1; }
cp .cache/restored/*.json .scores/
wait "$pid"
test "$(find .scores -name '*.json'|wc -l)" -eq 40
python3 results.py --collect | tee 统计复算-12-22.txt
