"""No source code or external dependencies needed to check the published table."""
import csv,collections,json
from pathlib import Path
root=Path(__file__).resolve().parent
with (root/'逐题核验.csv').open(encoding='utf-8-sig') as f:
    rows=list(csv.DictReader(f))
assert len(rows)==len(set(r['id'] for r in rows))==100
def yes(r,field):
    assert r[field] in ('True','False')
    return r[field]=='True'
def count(rows,*fields):
    return sum(all(yes(r,f) for f in fields) for r in rows)
def totals(rows):
    return {k:count(rows,k) for k in ['h_sound','h_det','h_gold','h_cross','v_sound','v_det','v_gold','v_cross']}
for r in rows:
    for m in ['h','v']:
        assert yes(r,m+'_sound')==(yes(r,m+'_det') and not yes(r,m+'_gold') and not yes(r,m+'_cross'))
        assert yes(r,m+'_det')==(r[m+'_mk']!='passed')
        assert yes(r,m+'_gold')==(r[m+'_gk']!='passed')
    assert (r['group']=='达标')==yes(r,'h_sound')
assert list(totals(rows).values())==[40,53,13,14,55,58,2,7]
def breakdown(by):
    result={}
    for k in sorted({r[by] for r in rows}):
        group=[r for r in rows if r[by]==k]
        result[k]=dict(n=len(group),**totals(group),both=count(group,'h_sound','v_sound'))
    return result
def cover(r):
    return {'':'未知','1.0':'全部','0.0':'零'}.get(r['h_hit'],'部分')
def hist(values):
    return dict(sorted(collections.Counter(values).items()))
miss=[r for r in rows if not yes(r,'h_det')]
fp=[r for r in rows if yes(r,'h_gold')]
loc=[r for r in rows if r['group']=='入口']
assert len(miss)==47 and all(r['h_gk']==r['h_mk']=='passed' for r in miss)
assert all(r['h_gk']==r['h_mk']=='assertion' and yes(r,'h_cross') for r in fp)
assert len(loc)==24 and all(cover(r) in ['零','未知'] for r in loc)
assert not any(r['mutant_cases_truncated_by_budget']=='True' for r in miss)
same=sum(r['gold_first_failure_index']==r['mutant_first_failure_index'] for r in fp)
control=[(r['gold_first_failure_index'],c.split('=')[1]) for r in fp for c in r['control_failures'].split()]
assert len(control)==23 and all(x==y for x,y in control)
assert sum(len(r['control_failures'].split()) for r in rows)==24
out=dict(total=totals(rows),projects=breakdown('repo'),groups=breakdown('group'),
         miss_coverage=hist(map(cover,miss)),location_coverage=hist(map(cover,loc)),
         location_leaf_mentions=count(loc,'mentions_leaf'),location_recovered_full_hit=sum(yes(r,'v_sound') and r['v_hit']=='1.0' for r in loc),
         fp_matching_first_position=same,control_matching_first_position=len(control),
         paired={k:hist((str(int(yes(r,'h_'+k)))+str(int(yes(r,'v_'+k))) for r in rows)) for k in ['sound','gold','det','cross']})
print(json.dumps(out,ensure_ascii=False,indent=2))
