import sys,os,json,concurrent.futures as cf
sys.path.insert(0,'deepagents_base')
from backend import Box,save,read,Path,guard
def put(e,name,data):
    assert not e.raw('bash','-c','cat >/tmp/'+name,stdin=data).returncode
def probe(k,phase):
    p=Path('.probes',phase,k)
    if (p/'result.json').exists():return
    r=read('.private/input.json')[k]
    sg=r['benchmark']=='SG'
    b=Box(read('.private/live.json')[k],p,sg)
    def call(mode,sel=''):
        q=b.raw('env','FORMAT='+('factory' if sg else 'pytest'),'SELECT='+sel,'timeout','60','python','/tmp/relations.py',mode)
        (p/(mode+sel+'.log')).write_bytes(q.stdout+q.stderr)
        try:return json.loads(q.stdout.split(b'EVIDENCE=')[-1].splitlines()[0])
        except Exception:return dict(reason='runner '+str(q.returncode))
    try:
        f=Path('.reader',k,'law.py')
        put(b,'law.py',f.read_bytes() if f.exists() else b'')
        put(b,'requirement.txt',r['text'].encode())
        put(b,'test_delivery.py',Path('.runs',phase,k,'final.py').read_bytes())
        for n in ['relations.py','bridge.py']:put(b,n,Path(n).read_bytes())
        plan=call('plan') if phase=='Seed_B1' else {}
        base=call('original')
        checks=[]
        for row in base.get('calls',[]):
            item=row['item']
            if not item:continue
            orig=base['status'].get(item)
            for side in ['good','bad']:
                if side not in row or orig not in ('pass','reject'):continue
                run=call('swap',str(row['at'])+side)
                injected=next((c for c in run.get('calls',[]) if c.get('injected')==side and c['item']==item and c['input']==row['input'] and c[side]==row[side]),None)
                end=run.get('status',{}).get(item) if injected else None
                flag=None
                if orig=='pass' and end=='pass' and side=='bad':flag='weak?'
                if orig=='pass' and end=='reject' and side=='good':flag='strict?'
                checks.append(dict(item=item,at=row['at'],side=side,before=orig,after=end,flag=flag))
        save(p/'result.json',dict(plan=plan,original=base,checks=checks))
        print(k,len(plan.get('points',[])),len(base.get('calls',[])),len(checks),flush=True)
    finally:b.close()
if __name__=='__main__':
    guard()
    with cf.ThreadPoolExecutor(10) as ex:list(ex.map(lambda k:probe(k,sys.argv[1]),Path('sample.txt').read_text().split()))
