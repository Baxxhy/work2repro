from results import *
from model import save
def export(label,arms):
    d={}
    for k in keys:
        d[k]={}
        for a in arms:
            draft=a.startswith('draft')
            p=Path('.runs',k,a.removeprefix('draft'))
            x=read(Path('.score',k,a+'.json'))
            done=read(p/'done.json')
            if not draft:assert x['sha']==done['sha']==hashlib.sha256((p/'final.py').read_bytes()).hexdigest()
            for y in x['versions'].values():
                y['error']=bool(y.get('error'))
                for key in ('errors','loaded','root'):y.pop(key,None)
            x['usage']={i:done[i] if not draft else 0 for i in ['steps','tools','tokens','wall']}
            d[k][a]=x
    save(label+'判定-12-22.json',d)
    report(d,label)
if __name__=='__main__':export(sys.argv[1],sys.argv[2:])
