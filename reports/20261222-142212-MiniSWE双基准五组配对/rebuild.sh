# Run from a clean copy with benchmark assets on 4x3090.
set -eu
export W=/root/Baxxhy/work2
source env.sh
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
test ! -e .runs
mkdir -p .cache
python prepare.py
jq -sc '.' .cache/input.json sg_catalog.json | (cd "$W/benchmarks/SpecGuardBench";python -B "$OLDPWD/mask_images.py") >.cache/images.jsonl
jq -s 'map({key:.[0],value:.[1]})|from_entries' .cache/images.jsonl >.cache/images.json
python seal.py
python build.py
python check_env.py
python base.py
python grader.py B0
python export.py 基线 B0 draftB0
python audit.py B0
python smoke.py
python method.py
python grader.py B1 D1 D2 D1R Full
python analysis.py
python chain.py
python probe_audit.py
python details.py
