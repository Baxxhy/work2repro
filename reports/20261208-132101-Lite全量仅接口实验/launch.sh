set -eu
r=$1
old=$2
cd "$r/.."
export HF_HOME="$PWD/.bootstrap/huggingface" PYTHONPATH="$r:$PWD/.bootstrap/FeatureBench:$PWD/SC-align:$PWD"
export SPEC_INTERFACE_AUDIT="$r/audit" SPEC_INTERFACE_OUT="$r/output"
.venv/bin/python "$r/run_interface.py" --spec-subset "$r/subset.tsv" --tag interface-lite100 --stages 1 >"$r/assembly.log" 2>&1
run=$(find "$r/output/runs" -mindepth 1 -maxdepth 1 -type d)
.venv/bin/python - "$r" "$old" "$run" <<'PY'
from pathlib import Path
import json,sys,shutil
root,old,run=map(Path,sys.argv[1:])
out=run/'baseline_output/local_codex_gpt-6-luna'
out.mkdir(parents=True,exist_ok=True)
sources={}
for p in sorted(old.glob('output/runs/*/baseline_output/local_codex_gpt-6-luna/*.json')):
    d=json.loads(p.read_text())
    assert d['model']=='gpt-6-luna' and len(d['certificates'])==1
    sid,c=next(iter(d['certificates'].items()))
    stem=d['instance_id']+'_'+sid
    events=old/'audit'/(stem+'.events.json')
    kinds=json.loads(events.read_text())
    assert c['code'].strip() and 'agent_message' in kinds and set(kinds)<={'agent_message','reasoning'}
    for f in [events,old/'audit'/(stem+'.prompt.txt')]:
        shutil.copyfile(f,root/'audit'/f.name)
    shutil.copyfile(p,out/p.name)
    sources[stem]=p.name
(root/'reused.json').write_text(json.dumps(sources,indent=2))
PY
.venv/bin/python "$r/run_interface.py" --spec-subset "$r/subset.tsv" --resume "$run" --skip-existing --stages 2 3 4 5 > "$r/run.log" 2>&1
