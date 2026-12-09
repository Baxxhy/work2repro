"""Save metrics and eligibility decisions, excluding model transcripts."""
import json
from pathlib import Path
import sys
job,ref=map(Path,sys.argv[1:])
subset=set(tuple(s.split()) for s in (job/'subset.tsv').read_text().splitlines())
def results(d):
    run,=(d/'output/runs').iterdir()
    tag='local_codex_gpt-6-luna'
    official=json.loads((run/'eval_reports/per_baseline.json').read_text())[tag]
    cross=set(official['negative_controls']['cross_spec_firing_certs'])
    out={}
    for line in (run/'differential/all_results.jsonl').read_text().splitlines():
        row=json.loads(line)
        for k,v in row['per_spec'].items():
            ident=(row['instance_id'],k)
            if ident not in subset:continue
            fired='::'.join([ident[0],tag,k]) in cross
            out['_'.join(ident)]=dict(scorable=v['valid_cert'] is not None,detected=v['missed'] is False,
                 fp=v['gold_firing'] is True,cross=fired,sound=v['valid_cert'] is True and not fired)
    assert len(out)==len(subset)
    return out
trial=results(job)
decisions={stem:json.loads((job/'plans'/stem/'shared_choice.json').read_text()) for stem in trial}
print(json.dumps(dict(baseline=results(ref),trial=trial,decisions=decisions,
    controls=json.loads((job/'driver.json').read_text()),positive=json.loads((job/'control.log').read_text().splitlines()[0]),
    negative=json.loads((job/'local-choice.json').read_text())),indent=2))
