set -euo pipefail
jq -sc '.' .cache/input.json sg_catalog.json | ssh -o ClearAllForwardings=yes 4x3090 "unset DOCKER_CONTEXT;export DOCKER_HOST=unix:///run/mutate-docker.sock;cd /root/Baxxhy/work2/benchmarks/SpecGuardBench && python3 -c $(printf '%q' "$(cat mask_images.py)")" >.cache/images.jsonl
jq -s 'from_entries' .cache/images.jsonl >/dev/null 2>&1 || true
jq -s 'map({key:.[0],value:.[1]})|from_entries' .cache/images.jsonl >.cache/images.json
