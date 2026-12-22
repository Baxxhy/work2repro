import sys,traceback,concurrent.futures as cf
sys.path.insert(0,'deepagents_base')
from main import Audit,Box,Path,guard,read,save,chat,create_deep_agent,time
from probe import put
from blind import law
def work(k):
    p=Path('.reader',k)
    if (p/'done.json').exists():return
    d=read('.private/input.json')[k]
    e=Box(read('.private/live.json')[k],p,d['benchmark']=='SG')
    try:
        for name,f in [('law.py',Path('.laws',k,'law.py')),('relations.py',Path('relations.py'))]:
            put(e,name,f.read_bytes() if f.exists() else b'')
        put(e,'requirement.txt',d['text'].encode())
        text="""Independently implement a small executable relation for this requirement. You have an unverified sketch or abstention in /tmp/law.py. Explore the real repository for object construction and public interfaces, edit /tmp/law.py and run python /tmp/relations.py plan. Your deliverable is this Python file. Even if exact output is unspecified, a local observable property may be determined. Derive expectations from the requirement, never copy observed outputs. Prefer a verdict applicable to different concrete inputs or receivers. Do not write tests. Production is read-only.\n"""+law[law.index('quote = '):]+'\nPublic entries:\n'+'\n'.join(d['entries']+d['signatures'])+'\nRequirement:\n'+d['text']
        (p/'prompt.txt').write_text(text)
        a=create_deep_agent(model=chat(p),backend=e)
        start=time.time();status='normal'
        try:
            state=a.invoke({'messages':[{'role':'user','content':text}]},config={'callbacks':[Audit(p)]})
            save(p/'messages.json',[m.model_dump() for m in state['messages']])
        except Exception as ex:
            status=type(ex).__name__;(p/'exception.log').write_text(traceback.format_exc())
        (p/'law.py').write_bytes(e.raw('cat','/tmp/law.py').stdout)
        save(p/'done.json',dict(status=status,seconds=time.time()-start))
        print(k,status,flush=True)
    finally:e.close()
guard()
with cf.ThreadPoolExecutor(12) as pool:list(pool.map(work,Path('sample.txt').read_text().split()))
