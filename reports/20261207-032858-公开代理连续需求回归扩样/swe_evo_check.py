"""Cross-check the published third-party SWE-EVO evaluation summaries."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("repository",type=Path)
args=p.parse_args()
retained=[]
sources=[]
for file in sorted((args.repository/"results").rglob("*_results.json")):
    report=json.loads(file.read_text())
    csv_name=file.with_name(file.name.replace("_results.json","_summary.csv"))
    with csv_name.open() as stream:
        indexed={r["instance_id"]:r for r in csv.DictReader(stream)}
    assert report["selected_count"]==10 and len(report["rows"])==10==len(indexed)
    for row in report["rows"]:
        other=indexed[row["instance_id"]]
        assert all(str(value)==other[key] for key,value in row.items())
        if row["instance_id"].startswith("psf__requests"):
            continue
        new_success=(row["patch_successfully_applied"] and row["fail_to_pass_success"]>0 and
                     row["fail_to_pass_failure"]==0 and
                     row["pass_to_pass_success"]+row["pass_to_pass_failure"]>0)
        candidate=new_success and row["pass_to_pass_failure"]>0
        retained.append({"run":report["run_id"],**row,"all_change_checks_pass":new_success,
                         "retained_check_failure":candidate})
    for source in (file,csv_name):
        sources.append(f"{hashlib.sha256(source.read_bytes()).hexdigest()}  {source.relative_to(args.repository)}")
with (ROOT/"真实仓库外部复现的成对核验-12-07.csv").open("w") as stream:
    writer=csv.DictWriter(stream,fieldnames=retained[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(retained)
(ROOT/"外部复现输入哈希-12-07.sha256").write_text("\n".join(sources)+"\n")
print(len(retained),sum(r["all_change_checks_pass"] for r in retained),
      Counter(r["instance_id"] for r in retained if r["retained_check_failure"]))
