"""Replay the gate alone on frozen round-two tests. Labels never enter model inputs."""
import argparse
import concurrent.futures
import json
from pathlib import Path
from fv_gate import ask,prepare,finish,write

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('round2',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--workers',type=int,default=8)
    args=ap.parse_args()
    run,=(args.round2/'output/runs').iterdir()
    tag='local_codex_gpt-6-luna'
    report=json.loads((run/'eval_reports/per_baseline.json').read_text())[tag]
    cross=set(report['negative_controls']['cross_spec_firing_certs'])
    fp=[]; sound=[]
    for line in (run/'differential/all_results.jsonl').read_text().splitlines():
        row=json.loads(line); name=row['instance_id']
        for key,value in row['per_spec'].items():
            if value['gold_firing'] is True: fp.append((name,key))
            elif value['valid_cert'] is True and '::'.join([name,tag,key]) not in cross: sound.append((name,key))
    assert len(fp)==19 and len(sound)==45
    cases=sorted(fp)+sorted(sound)[:5]
    assert len(set(cases))==24
    args.out.mkdir(exist_ok=False,parents=True)
    def process(case):
        name,key=case; stem=name+'_'+key
        dest=args.out/stem; dest.mkdir()
        frozen=args.round2/'plans'/stem
        data=json.loads((frozen/'input.json').read_text())
        blueprint=json.loads((frozen/'blueprint.json').read_text())
        write(dest/'input.json',data)
        cert=json.loads((run/'baseline_output'/tag/(stem+'.json')).read_text())
        code=cert['certificates'][key]['code']
        request=lambda instruction,payload:ask(Path.home()/'.local/bin/codex','gpt-6-luna',instruction,payload)
        prepare(dest,blueprint,data,request)
        new=finish(dest,code,request)
        (dest/'before.py').write_text(code); (dest/'after.py').write_text(new)
        diag=json.loads((dest/'fv_report.json').read_text())
        return dict(case=stem,group='fp' if case in fp else 'sound',**diag)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows=list(pool.map(process,cases))
    write(args.out/'summary.json',rows)

if __name__=='__main__': main()
