"""Compare output differences while requiring the Buildctl contract to remain stable."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

DIAMOND_ORDER={('base','left','right','top'),('base','right','left','top')}


def compare(first,second):
    stats=Counter()
    for a,b in zip(first,second,strict=True):
        assert {k:v for k,v in a.items() if k!='probes'} == {k:v for k,v in b.items() if k!='probes'}
        for x,y in zip(a['probes'],b['probes'],strict=True):
            stats['total']+=1
            if x==y:
                stats['exact']+=1
                continue
            z,w=deepcopy(x),deepcopy(y)
            if x['case']=='diamond':
                zlog,wlog=z['files'].pop('log.txt'),w['files'].pop('log.txt')
            elif x['case']=='diamond_no_cache':
                zlog,wlog=z.pop('log'),w.pop('log')
            else:
                raise AssertionError((a['model'],x,y))
            assert z==w and {tuple(zlog),tuple(wlog)}==DIAMOND_ORDER,(a['model'],x,y)
            stats['authorized_sibling_order']+=1
    return dict(stats)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('first',type=Path)
    p.add_argument('second',type=Path)
    a=p.parse_args()
    summary=compare(json.loads(a.first.read_text()),json.loads(a.second.read_text()))
    assert summary['total']==240
    print(json.dumps(summary,indent=2))
