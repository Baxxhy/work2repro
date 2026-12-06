"""Check the file-provenance contrasts against controlled expected effects."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path


def score(rows):
    labels=defaultdict(list)
    for x in rows:
        assert x['traced_exec']==1,x
        labels[x['project'],x['scenario']].append(x)
    assert len(labels)==11 and all(len(g)==4 for g in labels.values())
    file={'DPIPE':'output.csv.rejected','Checkpoint':'manifest.toml','Buildctl':'log.txt'}
    for (project,name), group in labels.items():
        expected_file=file[project]
        for r in group:
            f=r['files'][expected_file]
            if project=='DPIPE':
                assert r['exit']==0 and f['after']
                assert f['write_bytes']==(0 if name=='stale_reject' else 194)
                assert r['output_rows']==(5 if name=='stale_reject' else 3)
                if name in ('identical_rewrite','stale_reject'):
                    assert f['before']==f['after']
                if name=='stale_binary_after_build_failure':
                    assert r['build']['exit']!=0 and r['files']['dpipe']['before']==r['files']['dpipe']['after']==r['intended_binary']
            elif project=='Checkpoint':
                old=name.endswith('_old')
                assert r['exit']==(0 if old else 1)
                assert r['report']['lineage']['valid'] and r['report']['manifest']['valid']==old
                assert f['stable_read_digest'] is not None and f['read_bytes']==(269 if old else 273)
            else:
                count=6 if name=='no_cache' else 4
                assert r['exit']==0 and f['write']==count and len(r['activity'])==count
                assert r['reported_built']=={'default':2,'no_cache':3,'fixed_no_cache':4}[name]
                assert f['write_bytes']==sum(len(line)+1 for line in r['activity'])
        yield dict(project=project,scenario=name,n=len(group),
                   passing_exit=sum(r['exit']==0 for r in group),
                   file=expected_file,present_after=sum(r['files'][expected_file]['after'] is not None for r in group),
                   content_changed=sum(r['files'][expected_file]['before']!=r['files'][expected_file]['after'] for r in group),
                   saw_read=sum(r['files'][expected_file]['read_bytes']>0 for r in group),
                   saw_write=sum(r['files'][expected_file]['write_bytes']>0 for r in group),
                   read_bytes=group[0]['files'][expected_file]['read_bytes'],
                   write_bytes=group[0]['files'][expected_file]['write_bytes'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    rows=list(score(json.loads(a.data.read_text())))
    with a.output.open('w',newline='') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)
