from itertools import product
from pathlib import Path
root=Path(__file__).resolve().parent
exec((root/'score.py').read_text().split("if sys.argv[1]=='prepare':")[0])
for t in tasks:
    lo,hi=sorted((t['boundary'],t['new']))
    # Each threshold function is constant between adjacent cut points.
    values={0,lo-1,lo,lo+1,hi-1,hi,hi+1}
    counts={m:0 for m in modes[1:]}
    for f,g,n in product((False,True),(False,True),values):
        c={t['fixed']:f,t['group']:g,t['number']:n}
        changed=threshold(t,t['new'],n) and not threshold(t,t['boundary'],n)
        misses={
            'stale':not f and g and changed,
            'overbroad':not f and not g and changed,
            'lost_exception':f and not threshold(t,t['new'] if g else t['boundary'],n)
        }
        for m,different in misses.items():
            assert (result(t,c,m)!=result(t,c,'normal'))==different
            counts[m]+=different
    assert all(counts.values())
    assert sum(result(t,c,'normal')!=c['expected'] for c in old_suite(t))==1
    print(t['name'],counts)
