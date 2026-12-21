"""Recompute the path from conditions to actual observations. No effect on scoring."""
from collections import Counter
import csv
from plan import read,save
from separate import confirmed
from results import ARMS,paired

def dump(file,rows):
    with open(file,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def main():
    raw=read('版本与观测-12-22.json')
    plans=read('输入方案-12-22.json')
    cases=read('逐用例对照-12-22.json')
    details=[]
    with open('逐题三组-12-22.csv',encoding='utf-8-sig') as f:
        rows=[{k:(int(v) if v.isdigit() else float(v) if k.endswith('_seconds') else v) for k,v in r.items()} for r in csv.DictReader(f)]
    for r in rows:
        k=r['id']
        t=plans[k]
        sg=r['dataset']=='SG'
        ref,alt=('gold',k.rsplit('_',1)[1]) if sg else ('head','base')
        r['code_changed']=t['sha256']['mutation']!=t['sha256']['z3']
        for a in ARMS:
            v=raw[k]['arms'][a]
            target=v[alt]
            good=v[ref]
            seen=[]
            for i,case in enumerate(cases[k][a]):
                log=t['log'][i]
                ra=good['trace'].get(str(i),{})
                rb=target['trace'].get(str(i),{})
                solved=log['status']=='sat'
                fact=solved and a!='direct' and all(confirmed(log['rule'],s.get('readback')) for s in [ra,rb])
                seen.append(dict(id=k,repo=r['repo'],dataset=r['dataset'],arm=a,slot=i,solved=solved,
                    same_plan=log['z3']==log['mutation'],model_sufficient=log['model_sufficient'],
                    asks=bool(case['point']),readback=case['realized'],separates=fact,
                    reaches=fact and case['observed'],effective=fact and case['diff'],
                    observed=case['observed'],raw_diff=case['observed'] and ra['digest']!=rb['digest'],
                    diff=case['diff'],flip=case['flip'],rejected=case['rejected'],ref=case['ref'],
                    fault=case['fault'],setup=good.get('setup',''),error=ra.get('call_error','')))
            details.extend(seen)
            for field in ['asks','readback','separates','reaches','effective','raw_diff']:
                r[a+'_'+field]=sum(s[field] for s in seen)
            r[a+'_strict_fp']=int(r[a+'_eligible'] and (not r[a+'_clean'] or r[a+'_cross']))
            r[a+'_strict_miss']=int(r[a+'_eligible'] and r[a+'_clean'] and not r[a+'_cross'] and not r[a+'_hit'])
    dump('逐条条件与执行-12-22.csv',details)
    dump('逐题机制-12-22.csv',rows)
    results={}
    for b in ['SG','TE','all']:
        batch=[r for r in rows if b=='all' or r['dataset']==b]
        res={}
        for key,part in [('all',batch),('different',[r for r in batch if r['code_changed']]),
                         ('eligible',[r for r in batch if all(r[a+'_eligible'] for a in ARMS)])]:
            item={'n':len(part)}
            for a in ARMS:
                item[a]={m:sum(r[a+'_'+m] for r in part) for m in
                    ['asks','readback','separates','reaches','effective','raw_diff','observed','diff','flip','rejected',
                    'changed_view','hit','strict','strict_fp','strict_miss','clean','seconds']}
                item[a]['distinct_tasks']={m:sum(bool(r[a+'_'+m]) for r in part)
                    for m in ['separates','reaches','raw_diff','observed','effective']}
            item['pairs']={a+'-'+c:{m:paired(part,a,c,m) for m in ('changed_view','hit','strict','asserted')}
                           for a,c in [('z3','mutation'),('mutation','direct'),('z3','direct')]}
            res[key]=item
        results[b]=res
        print(b,len(batch),'different code',res['different']['n'],'solver sat',sum(r['solved'] for r in batch),
              'model sufficient',sum(r['sufficient'] for r in batch),'conditions changed',sum(r['altered'] for r in batch))
        for a in ARMS:
            m=res['all'][a]
            print(a,*[f'{f}={m[f]}' for f in ['asks','readback','separates','reaches','effective','observed','changed_view','hit','strict']])
    save('机制与子集-12-22.json',results)
if __name__=='__main__':main()
