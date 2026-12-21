"""The constructor sees design briefs, never the arm, solver logs or implementations."""
import sys
from plan import read,query,save,Path,batch,MAKE
from separate import separate

ARMS=('direct','mutation','z3')

def fetch(d,key,i,default):
    rows=d.get(key) if isinstance(d,dict) else None
    return rows[i] if isinstance(rows,list) and i<len(rows) else default

def design(direct,mutation):
    briefs={a:[] for a in ARMS}
    log=[]
    for i in range(3):
        desc=fetch(direct['design'],'briefs',i,fetch(direct['ideas'],'ideas',i,'Find a distinct boundary input.'))
        briefs['direct'].append(desc)
        idea=fetch(mutation['ideas'],'ideas',i,'Test a different relevant behavior.')
        raw=fetch(mutation['design'],'rules',i,{})
        r=raw if isinstance(raw,dict) else {}
        record=separate(r)
        log.append(dict(rule=r,**record))
        for a in ('mutation','z3'):
            briefs[a].append(dict(idea=idea,facts=r.get('facts',{}),conditions=record[a]))
    return dict(briefs=briefs,log=log)

def make(k,t,driver,briefs,arm):
    d=Path('.runs',k,'construct',arm)
    src=query(d,4,MAKE,dict(requirement=t,driver=driver,briefs=briefs),False)
    save(d/'result.json',src)

def schedule(k,t):
    folder=Path('.runs',k)
    direct,mutation,driver=[read(folder/a/'result.json') for a in ['direct','mutation','driver']]
    record=design(direct,mutation)
    save(folder/'conditions.json',record)
    briefs=record['briefs']
    return [(make,k,t,driver,briefs[a],a) for a in ARMS if a!='z3' or briefs['mutation']!=briefs['z3']]

if __name__=='__main__':
    db=read('.cache/input.json')
    jobs=[]
    for k,t in db.items():
        if all(Path('.runs',k,a,'result.json').exists() for a in ['direct','mutation','driver']):
            jobs.extend(schedule(k,t))
    print('construction requests including cache',len(jobs),flush=True)
    batch(jobs,int(sys.argv[1]))
