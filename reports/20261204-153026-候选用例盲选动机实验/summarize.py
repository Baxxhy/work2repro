import csv
from pathlib import Path
root=Path(__file__).resolve().parent
with (root/'盲选逐套评分-12-04.csv').open() as f:
    rows=list(csv.DictReader(f))
for project in ('Oscar','Sylius'):
    trials=[r for r in rows if r['project']==project and int(r['job'])]
    print(project,'choice/forced', len(trials),sum(r['project']==project and not int(r['job']) for r in rows))
    for label,group in [('positive_feasible',[r for r in trials if int(r['target']) and int(r['feasible_choices'])]),('discriminating',[r for r in trials if int(r['target']) and 0<int(r['feasible_choices'])<int(r['valid_choices'])])]:
        print(label,len(group), 'model',sum(r['model']==r['target'] for r in group),'submitted',sum(r['final']==r['target'] for r in group),'chance expected successes',round(sum(int(r['feasible_choices'])/int(r['valid_choices']) for r in group),3))
    print('zero target',sum(int(r['target'])==0 for r in trials),'infeasible',sum(int(r['feasible_choices'])==0 for r in trials),'malformed',sum(int(r['wellformed'])==0 for r in trials))
