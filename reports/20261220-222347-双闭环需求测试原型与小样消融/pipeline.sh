#!/usr/bin/env bash
# Run from a clean sibling copy of the sources, never overwrite a frozen archive.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export DOCKER_HOST=unix:///run/mutate-docker.sock
unset DOCKER_CONTEXT
test ! -e 冻结-12-20.txt && test ! -e .work || { echo 'Use a new diagnostics directory.'; exit 2; }
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
: "${SG_HOST:?supply SSH host}"
: "${SG_ROOT:?supply absolute SpecGuardBench path}"
[[ $SG_ROOT =~ ^/[A-Za-z0-9_./-]+$ ]]
remote="$SG_ROOT/dual-$(date +%s)-$$"
workers=${WORKERS:-5}
ssh -o ClearAllForwardings=yes "$SG_HOST" "mkdir '$remote'"
stage() {
 local cmd=$1
 shift
 scp -q -o ClearAllForwardings=yes "$cmd" "$@" "$SG_HOST:$remote/"
 ssh -o ClearAllForwardings=yes "$SG_HOST" "cd '$remote' && python3 -B -u '$cmd'"
}
generate() {
 python3 -u "$1" "$workers" | tee ".$1.log"
 ! grep -q FAILED ".$1.log" || exit 1
}
python3 prepare.py
generate draft.py
python3 ready.py
generate cells.py
python3 te_surface.py >TE接口-12-20.jsonl
stage sg_surface.py surface.py SG_draft.json >SG接口-12-20.json
stage sg_metadata.py metadata_only.py >公开签名-12-20.json
generate ground.py
python3 te_check.py >TE复查-12-20.jsonl
# A batch without any required fixes has an empty metadata dictionary.
stage sg_check.py surface.py SG_fixed.json >SG复查-12-20.json
generate formal.py
generate duel.py
python3 duel.py after
python3 freeze.py
sha256sum -c 冻结-12-20.txt
generate simulate.py
generate adapter.py
sha256sum -c 补验冻结-12-20.txt
python3 - <<'PY'
import json
p=json.load(open('SG_probes.json'))
for k,r in json.load(open('SG_api.json')).items():p[k]['Adapter']=r['Adapter']
json.dump(p,open('SG_isolated.json','w'))
PY
python3 te_solo.py >TE独立执行-12-20.jsonl
stage sg_solo.py inside.py solo.py SG_isolated.json >SG独立执行-12-20.jsonl
mkdir standalone
cp score.py SG_probes.json TE_probes.json standalone/
cp TE独立执行-12-20.jsonl standalone/TE执行-12-20.jsonl
cp SG独立执行-12-20.jsonl standalone/SG执行-12-20.jsonl
(cd standalone && python3 score.py)
python3 - <<'PY'
from audit import metrics
print(metrics('SG独立执行-12-20.jsonl',['Dual','Adapter'])[1])
PY
