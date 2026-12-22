"""Only record trial counts. Unanchored predictions are not established facts."""
from plan import read,Path
from compare import write
from collections import Counter
rows=[]
for k in Path('sample.txt').read_text().split():
    for d in '01':
        root=Path('.runs',k,d)
        p=Path('.diagnostic',k,d,'offline.json')
        data=read(p)
        before=data.pop('before')
        after=data.pop('after')
        seed=read(root/'draft.json')
        checked=read(root/'1/final.json')['checked']
        row=dict(key=k,bench='SG' if '__' in k else 'TE',design1=int(d),**data,main=len(checked),
                 proposed_cross=sum(r['role']=='cross' for r in before),
                 proposed_escape=sum(r['role']=='cross' and r['accepted'] for r in before),
                 error=bool(seed['run'].get('unavailable')),replayed=len(before))
        for b in '01':
            a={(t['key'],t['source']):t['accepted'] for t in after[b] if t['role']=='cross'}
            wrong={(t['key'],t['source']) for t in before if t['role']=='cross' and t['accepted']}
            row['seen_again_'+b]=len(wrong & a.keys())
            row['corrected_'+b]=sum(not a[t] for t in wrong & a.keys())
            row['unavailable_final_'+b]=bool(read(root/b/'final.json')['run'].get('unavailable'))
        rows.append(row)
write('补充回放',rows)
for bench in ('SG','TE'):
    for d in [0,1]:
        group=[r for r in rows if r['bench']==bench and r['design1']==d]
        print(bench,d,{q:(sum(bool(r[q]) for r in group),sum(r[q] for r in group)) for q in list(group[0])[3:]})
