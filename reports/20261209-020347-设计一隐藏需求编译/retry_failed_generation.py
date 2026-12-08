"""Resume a complete pipeline once for Lite specs missing a usable certificate."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()
job = Path.cwd()
assert (job / "launch.sh").is_file()
run, = (job / "output/runs").iterdir()
specs = {f"{item}_{spec}": spec for item, spec in (
    row.split() for row in (job.parent / "data/lite_set.tsv").read_text().splitlines()
    if row.strip() and not row.startswith("#")
)}
assert len(specs) == 100
outputs = run / "baseline_output/local_codex_gpt-6-luna"
retry = {}
for stem, spec in specs.items():
    path = outputs / f"{stem}.json"
    if not path.is_file():
        retry[stem] = "missing_artifact"
        continue
    try:
        result = json.loads(path.read_bytes())
    except json.JSONDecodeError:
        retry[stem] = "invalid_artifact"
        continue
    certs = result.get("certificates") or {}
    code = certs.get(spec, {}).get("code")
    if set(certs) != {spec} or not isinstance(code, str) or not code.strip():
        retry[stem] = "missing_usable_certificate"
print(json.dumps({"usable": 100-len(retry), "retry": retry}, indent=2))
if not args.apply or not retry:
    raise SystemExit()
pid = int((job / "pid").read_text())
process_path = Path(f"/proc/{pid}/stat")
if process_path.exists() and process_path.read_text().rsplit(")",1)[1].split()[0] != "Z":
    raise RuntimeError("Pipeline remains live")
stats = json.loads((run / "pipeline_stats.json").read_text())
assert 5 in stats["stages_run"]
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
archive = job / f"retry-evidence-{stamp}"
archive.mkdir()
(archive / "retry.json").write_text(json.dumps(retry, indent=2))
for path in (run / "pipeline_stats.json", run / "eval_reports/per_baseline.json"):
    (archive / path.name).write_bytes(path.read_bytes())
for stem in retry:
    cert = outputs / f"{stem}.json"
    if cert.exists():
        cert.rename(archive / cert.name)
    plan = job / "plans" / stem
    if plan.exists():
        plan.rename(archive / stem)
# Existing successful tests and their proof arms are recovered by the official runner.
with (job / "run.log").open("ab") as out:
    process = subprocess.Popen(
        ["bash","launch.sh","--resume",str(run),"--stages","2","3","4","5",
         "--skip-existing","--n-concurrent","12"], stdin=subprocess.DEVNULL,
        stdout=out, stderr=out, start_new_session=True
    )
(job / "pid").write_text(str(process.pid))
print(f"Started retry PID {process.pid}")
