import csv
from pathlib import Path
p=Path(__file__).resolve().parent
for filename in ['逐套对照-12-04.csv','提示组逐套对照-12-04.csv']:
    rows=list(csv.DictReader((p/filename).open()))
    for key in ['all_unique','split_before','interleave_evenly','all']:
        take=[r for r in rows if key=='all' or r['task']==key]
        print(filename,key,'suites',len(take),'valid',sum(r['valid']=='True' for r in take),'kill',sum(r['detected']=='True' for r in take),'case_total',sum(int(r['cases']) for r in take),'pass_fixed',sum(int(r['passed_fixed']) for r in take),'differential_cases',sum(int(r['distinguishing']) for r in take))
