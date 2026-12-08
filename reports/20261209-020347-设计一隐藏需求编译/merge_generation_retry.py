"""Keep first-attempt evidence and import only verified retry certificates."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

job = Path.cwd()
retry = job.with_name(job.name+"-generation-retry")
def finished(folder, expected_stage):
    run, = (folder / "output/runs").iterdir()
    pid = int((folder / "pid").read_text())
    process = Path(f"/proc/{pid}/stat")
    if process.exists() and process.read_text().rsplit(")",1)[1].split()[0] != "Z":
        raise RuntimeError(f"{folder.name}: pipeline still live")
    assert expected_stage in json.loads((run / "pipeline_stats.json").read_text())["stages_run"]
    return run

main_run = finished(job,5)
retry_run = finished(retry,2)
assert (main_run/"eval_tasks.jsonl").read_bytes() == (retry_run/"eval_tasks.jsonl").read_bytes()
for file in ("compile_requirement.py","run_hidden.py","native_adapter.py","mask_view.py","hide_runtime.py"):
    assert hashlib.sha256((job/file).read_bytes()).digest() == hashlib.sha256((retry/file).read_bytes()).digest()
pairs = [tuple(s.split()) for s in (retry/"retry.tsv").read_text().splitlines()]
assert 0 < len(pairs) <= 5
folder = "baseline_output/local_codex_gpt-6-luna"
artifacts = []
for iid, spec in pairs:
    stem = f"{iid}_{spec}"
    source = retry_run/folder/f"{stem}.json"
    if not source.is_file():
        continue
    data = json.loads(source.read_bytes())
    certs = data.get("certificates") or {}
    if set(certs) != {spec} or not certs[spec].get("code","").strip():
        continue
    assert (data["instance_id"], data["model"]) == (iid, "gpt-6-luna")
    target = main_run/folder/source.name
    if target.is_file():
        assert not json.loads(target.read_bytes()).get("certificates")
    artifacts.append((stem,source,target))
assert artifacts
archive = job / f"retry-evidence-{datetime.now():%Y%m%d-%H%M%S}"
archive.mkdir()
for path in (main_run/"pipeline_stats.json",main_run/"eval_reports/per_baseline.json"):
    shutil.copy2(path,archive/path.name)
for stem, source, target in artifacts:
    if target.exists():
        target.rename(archive/target.name)
    plan = job/"plans"/stem
    if plan.exists():
        plan.rename(archive/stem)
    shutil.copytree(retry/"plans"/stem,plan)
    shutil.copy2(source,target)
(archive/"merged.json").write_text(json.dumps([stem for stem,_,_ in artifacts],indent=2))
with (job/"run.log").open("ab") as log:
    process = subprocess.Popen(["bash","launch.sh","--resume",str(main_run),"--stages","2","3","4","5",
                                "--skip-existing","--n-concurrent","12"],stdout=log,stderr=log,
                               stdin=subprocess.DEVNULL,start_new_session=True)
(job/"pid").write_text(str(process.pid))
print(f"Imported {len(artifacts)} certificates; resumed PID {process.pid}")
