"""Capture operational progress only. Never consume benchmark verdicts in generation."""
import csv,hashlib,time
from pathlib import Path
from plan import read,folder,tasks
from collections import Counter

def main():
    out=Path('启动进度-12-22.csv')
    rows=[]
    inputs=read('.cache/input.json')
    for k in tasks():
        root=folder(k)
        def optional(name):
            p=root/(name+'.json')
            return read(p) if p.is_file() else {}
        m=optional('match')
        a=optional('audit')
        versions=Path('.scores',k+'.json')
        counts=Counter()
        for r in a.get('before',[]):counts.update(r['issues'])
        rows.append(dict(dataset=inputs[k]['benchmark'],repo=inputs[k]['repo'],task=k,
            spec=int((root/'1.json').exists()),lean_match=int(bool(m)),states=len(m.get('lean_rows',[])),
            draft=int((root/'draft.py').exists()),defender=int((root/'4.json').exists()),
            attacker=int((root/'5.json').exists()),checked=len(a.get('before',[])),
            collision=counts['collision'],unstable=counts['unstable'],revised=int(a.get('edited',False)),
            delivered=int((root/'delivery.json').exists()),scored=int(versions.exists()),
            sha256=hashlib.sha256((root/'delivery.json').read_bytes()).hexdigest() if (root/'delivery.json').exists() else ''))
    with out.open('w',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)
    for d in ('SG','TE'):
        subset=[r for r in rows if r['dataset']==d]
        print(d,len(subset),{s:sum(r[s] for r in subset) for s in list(rows[0])[3:-1]})
    print(time.strftime('%F %T'))
if __name__=='__main__':main()
