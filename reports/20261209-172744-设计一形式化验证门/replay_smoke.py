"""Use the official scorer on exactly the frozen 24 tests, replaying changed files."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('round2',type=Path);ap.add_argument('pipeline',type=Path)
    args=ap.parse_args()
    base=args.round2.resolve(); job=args.pipeline.resolve()
    rows=json.loads((job/'smoke24/summary.json').read_text())
    assert len(rows)==24 and len({r['case'] for r in rows})==24
    root=job/'smoke-replay'
    root.mkdir(exist_ok=False)
    run,=(base/'output/runs').iterdir()
    tag='local_codex_gpt-6-luna'
    selected={}
    for row in rows:
        name,key=row['case'].rsplit('_',1);selected.setdefault(name,[]).append(key)
    subset=root/'subset.tsv'
    subset.write_text(''.join(f'{name}\t{key}\n' for name,keys in selected.items() for key in keys))
    args0=['bash',str(job/'launch.sh'),'--enable-fv','--spec-subset',str(subset),'--output-dir',str(root),'--tag','fv-smoke24']
    subprocess.run(args0+['--stages','1'],check=True)
    trial,=(root/'runs').iterdir()
    gen=trial/'baseline_output'/tag
    gen.mkdir(parents=True,exist_ok=True)
    proofs=trial/'proof_results'/tag
    proofs.mkdir(parents=True,exist_ok=True)
    expected=set()
    for row in rows:
        stem=row['case']; idx=stem.rsplit('_',1)[1]
        original=json.loads((run/'baseline_output'/tag/(stem+'.json')).read_text())
        code=original['certificates'][idx]['code']
        assert code==(job/'smoke24'/stem/'before.py').read_text()
        after=(job/'smoke24'/stem/'after.py').read_text()
        original['certificates'][idx]['code']=after
        (gen/(stem+'.json')).write_text(json.dumps(original))
        for p in (run/'proof_results'/tag).glob(stem+'_*.json'):
            expected.add(p.name)
            if code==after: shutil.copyfile(p,proofs/p.name)
    assert len(expected)>=48
    subprocess.run(args0+['--resume',str(trial),'--stages','2','3','4','5','--skip-existing','--n-concurrent','6'],check=True)
    assert expected=={p.name for p in proofs.glob('*.json')}
    counts=json.loads((trial/'eval_reports/per_baseline.json').read_text())[tag]['counts']
    assert counts['certs']==24
    (root/'score.json').write_text(json.dumps({'arms':len(expected),'counts':counts},indent=2))
if __name__=='__main__':main()
