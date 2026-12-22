from summary import *
def table(file):
 with open(file+'.csv',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
raw={(r['task'],r['arm']):r for r in table('results') if r['version']=='final'}
logs={(r['task'],r['arm']):r for r in table('trajectory_summary')}
rows=[];out=[]
for k in keys:
 t={a:raw[k,a] for a in arms}
 d=dict(task=k,repo=t['Full']['repo'],bench=bench(k))
 for a in arms:
    d[a]=int(t[a]['strict']);d[a+'_hit']=int(t[a]['hit']);d[a+'_ref']=int(t[a]['clean']);d[a+'_status']=logs[k,a]['status']
 rows.append(d)
 if len({d[a] for a in arms})>1 or len({d[a+'_hit'] for a in arms})>1:
    print(k,' '.join(''.join(str(d[a+j]) for j in ('','_hit','_ref')) for a in arms))
dump('by_task',rows)
for b in ('SG','TE'):
 for a in arms:
    rr=[d for d in rows if d['bench']==b and d[a+'_status']==d['Review_status']=='normal']
    x=[r[a]-r['Review'] for r in rr]
    out.append(dict(bench=b,dest=a,vs='Review',n=len(rr),win=x.count(1),loss=x.count(-1),tie=x.count(0),net=sum(x)))
    if a=='Full':print(out[-1])
dump('normal_only',out)
for r in table('paired_comparison'):
 if r['metric']=='strict' and r['source'] in ('Review','D1','D2','Seed_B1') and r['dest']!='Seed_B1':
    print(*(r[x] for x in ['bench','source','dest','wins','losses','ties','exact_p']))
