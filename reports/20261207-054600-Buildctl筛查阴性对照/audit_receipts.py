"""Recompute scope-limited archived verdicts for the frozen stratum."""
import argparse
from pathlib import Path
import csv
import hashlib
import re

ROOT=Path(__file__).resolve().parent


def audit(root):
    rows=[]
    with (ROOT/'冻结的阴性试验-12-07.csv').open(newline='') as f:
        for sample in csv.DictReader(f):
            for stage in (1,2):
                relative=sample['verifier_path'].replace('/round-2/',f'/round-{stage}/')
                path=root/relative
                text=path.read_bytes()
                lines=text.decode().splitlines()
                summary=[l for l in lines if l.startswith(('CASE_SUMMARY ', 'CASE_SUMMARY_BY_ORIGIN '))]
                selected=[l for l in lines if re.match(r'^CASE_RESULT .*requirement_ref=(selective-targets|diamond-deps) ',l)]
                assert len(selected)==10 and all('status=success ' in l for l in selected)
                rows.append((sample['model'],stage,len(selected),hashlib.sha256(text).hexdigest(),'; '.join(summary)))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('extracted',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    with args.output.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('model','stage','selected_old_green','log_sha256','official_summary'))
        w.writerows(audit(args.extracted))
