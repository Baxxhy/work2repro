"""Supplementary sensitivity and task-level attribution from archived results."""
import csv
from collections import Counter
from pathlib import Path
from plan import read
from results import ARMS,paired
from model import save
def main():
    raw=read('版本与观测-12-22.json')
    plans=read('输入方案-12-22.json')
    history=read('历史批次交集-12-22.json')
    cases=read('逐用例对照-12-22.json')
    with open('逐题三组-12-22.csv',encoding='utf-8-sig') as f:
        allrows=[{k:(int(v) if v.isdigit() else v) for k,v in row.items()} for row in csv.DictReader(f)]
    for row in allrows:
        row['prior']=row['id'] in history[row['dataset']]
    summary={}
    for bench in ['SG','TE','all']:
        rows=[r for r in allrows if bench=='all' or r['dataset']==bench]
        groups={'all':rows, 'different_inputs':[r for r in rows if r['moved']=='True'],
                'both_observable':[r for r in rows if all(r[a+'_observed'] for a in ARMS)],
                'common_eligible':[r for r in rows if all(r[a+'_eligible'] for a in ARMS)],
                'outside_295':[r for r in rows if not r['prior']]}
        summary[bench]={}
        for key,part in groups.items():
            s={'size':len(part)}
            for a in ARMS:
                s[a]={m:sum(int(r[a+'_'+m]) for r in part)
                      for m in ('changed_view','strict','asserted','checked_view','clean','covered','observed','hit')}
            s['paired']={m:paired(part,'z3','mutation',m) for m in ['changed_view','strict']}
            summary[bench][key]=s
        print(bench,'moved',summary[bench]['different_inputs']['size'],'outside',summary[bench]['outside_295']['size'])
    save('子集核对-12-22.json',summary)
    with open('案例明细-12-22.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['id','repo','prior_295','changed_inputs','arm','predicted','realized','observed',
                    'different','clean','strict','correct_version','fault_version','setup','call_error'])
        for row in allrows:
            k=row['id']
            for a in ARMS:
                av=raw[k]['arms'][a]
                v,u=('gold',k.rsplit('_',1)[1]) if '__' in k else ('head','base')
                w.writerow([k,row['repo'],row['prior'],row['moved'],a]+
                    [row[a+'_'+key] for key in ['covered','realized','observed','diff','clean','strict']]+
                    [' '.join(av[t]['tests'].values()) for t in (v,u)]+
                    [av[v].get('setup',''),' '.join(x.get('call_error','') for x in av[v]['trace'].values()).strip()])
if __name__=='__main__':main()
