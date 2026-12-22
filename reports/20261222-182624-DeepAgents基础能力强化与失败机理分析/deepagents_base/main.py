from backend import *
from deepagents import create_deep_agent
from langchain_core.callbacks import BaseCallbackHandler
import sys,traceback,concurrent.futures as cf
class Audit(BaseCallbackHandler):
    def __init__(self,p):self.p=p;self.lock=threading.Lock()
    def event(self,**args):
        with self.lock:
            with (self.p/'events.jsonl').open('a') as f:f.write(json.dumps(dict(at=time.time(),**args),default=str)+'\n')
    def on_tool_start(self,serialized,input_str,*,run_id,inputs=None,**kw):
        self.event(kind='start',id=str(run_id),name=serialized['name'],call_id=kw.get('tool_call_id'),inputs=inputs or input_str)
    def on_tool_end(self,output,*,run_id,**kw):
        self.event(kind='end',id=str(run_id),call_id=getattr(output,'tool_call_id',None),output=getattr(output,'content',str(output)))
    def on_tool_error(self,error,*,run_id,**kw):self.event(kind='error',id=str(run_id),error=str(error))
    def on_chat_model_start(self,serialized,messages,*,metadata=None,**kw):
        self.event(kind='model',step=(metadata or {}).get('langgraph_step'),node=(metadata or {}).get('langgraph_node'))
    def on_chain_start(self,serialized,inputs,*,metadata=None,**kw):
        self.event(kind='node',node=(metadata or {}).get('langgraph_node'),step=(metadata or {}).get('langgraph_step'))
def prompt(k,r):
    d=read('.private/input.json')[k]
    protocol="""Save standalone pytest tests (test_* functions) at /tmp/test_delivery.py. This is the Base version and may contain defects. Run python -m pytest -q /tmp/test_delivery.py as appropriate.""" if d['benchmark']=='TE' else """Save a standalone Python module at /tmp/test_delivery.py exposing global target directly bound to the imported callable, build_cases() yielding fresh dictionaries with exactly args (tuple) and kwargs (dict), and check_case(case) invoking target(*case["args"], **case["kwargs"]) with assertions. Raise AssertionError on mismatch. Do not run on import. You can run python /tmp/check.py. The reference implementation is available."""
    return """Generate executable functional tests to verify the following requirement. Explore the real repository, production source, existing tests and documentation as needed. Run and debug your tests when appropriate. Distinguish test errors from potential requirement violations. Do not weaken a requirement-grounded assertion just to pass. Production is read-only. Your shell and files share the same container. Repository root: """+r['root']+'\n'+protocol+'\nPublic entries:\n'+'\n'.join(d['entries']+d['signatures'])+'\nRequirement:\n'+d['text']
runner="""from test_delivery import *
for i,case in enumerate(build_cases()):
    assert set(case)=={'args','kwargs'}
    check_case(case)
    print(i,'pass')
"""
def run(k):
    p=Path('.runs',phase,k)
    if (p/'done.json').exists():return
    if (p/'calls').exists():raise RuntimeError('pending session, inspect before continuing')
    row=read('.private/runtime.json')[k];sg='__' in k
    if phase.startswith('fixture'):
        row=dict(row,repo=str(Path('.private/demo').resolve()),mounts=[])
    for i in range(3):
        try:e=Box(row,p,sg);break
        except Exception:
            save(p/f'startup_{i}.json',dict(error=traceback.format_exc()))
            if i==2:raise
    try:
        q=e.raw('bash','-c','set -e;test ! -e .git;test ! -w .;test ! -e /var/run/docker.sock;python -V;python3 -V;rg --version;pwd;ls -a')
        save(p/'isolation.json',dict(rc=q.returncode,out=q.stdout.decode(),err=q.stderr.decode()))
        assert not q.returncode
        if sg:assert not e.raw('bash','-c','cat >/tmp/check.py',stdin=runner.encode()).returncode
        text=prompt(k,row)+read('suffix.json').get(phase.split('_')[-1],'')
        if phase.startswith('fixture'):
            text="""Read /workspace/mathdemo.py with read_file. Use write_file to create /tmp/test_delivery.py with a pytest test for twice(2)==4. Run it with execute. Read the traceback from this intentional typo in the import (initially import from missing_demo), then fix the test and run it again."""
        (p/'prompt.txt').write_text(text)
        model=chat(p)
        a=create_deep_agent(model=model,backend=e)
        start=time.time();status='normal'
        try:
            state=a.invoke({'messages':[{'role':'user','content':text}]},config={'callbacks':[Audit(p)]})
            save(p/'messages.json',[m.model_dump() for m in state['messages']])
        except Exception as ex:
            status=type(ex).__name__; (p/'exception.log').write_text(traceback.format_exc())
        src=e.snapshot()
        if status!='normal':src=(p/'last.py').read_bytes() if (p/'last.py').exists() else b''
        if not (p/'draft.py').exists():(p/'draft.py').write_bytes(b'')
        (p/'final.py').write_bytes(src)
        save(p/'done.json',dict(status=status,valid=valid(src,sg),sha=hashlib.sha256(src).hexdigest(),start=start,seconds=time.time()-start))
        print(k,status,len(src),len(list(p.glob('calls/*'))),flush=True)
    finally:e.close()
if __name__=='__main__':
    guard();phase=sys.argv[1];config=read('experiment_config.json')
    keys=sys.argv[2:] or (config['smoke'] if phase=='smoke' else [r['task_id'] for r in read('manifest.json')])
    with cf.ThreadPoolExecutor(config['workers']) as pool:
        jobs={pool.submit(run,k):k for k in keys}
        for f in cf.as_completed(jobs):
            try:f.result()
            except Exception:print('failure',jobs[f]);traceback.print_exc()
