#!/usr/bin/env bash
set -euo pipefail
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
export B=${B:-/root/Baxxhy/work2/benchmarks/testexplora-local}
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
mkdir -p .cache .deps
ssh -o ClearAllForwardings=yes 4x3090 'cd /root/Baxxhy/work2/benchmarks/SpecGuardBench; python3 -' > .cache/sg.json <<'PY'
import json
lite={tuple(x.strip().split()) for x in open("data/lite_set.tsv") if not x.startswith("#")}
result={}
for line in open("data/full_set.jsonl"):
    r=json.loads(line); i=r["instance_id"]; s=r["spec"]; k=s["spec_id"]
    if (i,k) in lite:result[i+"_"+k]=dict(text=s["text"],entries=[v["file"]+":"+v["function"] for v in s["code_mapping"]])
print(json.dumps(result))
PY
python3 select_inputs.py
python3 signatures.py >.cache/te_headers.json
jq -cn --slurpfile p .cache/public.json --rawfile s signatures.py --slurpfile i sg_catalog.json '[$p[0],$s,$i[0]]'|ssh -o ClearAllForwardings=yes 4x3090 "unset DOCKER_CONTEXT;export DOCKER_HOST=unix:///run/mutate-docker.sock; test \"\$(docker info --format '{{.DockerRootDir}}')\" = /root/lby-docker && python3 -c $(printf '%q' "$(cat sg_headers.py)")" >.cache/sg_headers.json
jq -s '.[0] as $d| (.[1]+.[2]) as $h | $d|with_entries(.value.signatures=$h[.key])' .cache/public.json .cache/te_headers.json .cache/sg_headers.json > .cache/input.json
sed 's|  public-input.json$|  .cache/input.json|' 生成冻结-12-21.txt | sha256sum -c -
