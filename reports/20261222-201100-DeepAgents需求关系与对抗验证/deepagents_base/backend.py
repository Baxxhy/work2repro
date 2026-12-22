import os,threading,subprocess as sp,shlex,uuid,time,ast,hashlib
from model import *
from deepagents.backends.sandbox import BaseSandbox
from deepagents.backends.protocol import ExecuteResponse,FileUploadResponse,FileDownloadResponse
def docker(*a,stdin=None):
    return sp.run(['docker',*a],capture_output=True,input=stdin)
def guard():
    assert os.environ.get('DOCKER_HOST')=='unix:///run/mutate-docker.sock' and not os.getenv('DOCKER_CONTEXT')
    assert docker('info','--format','{{.DockerRootDir}}').stdout.strip()==b'/root/lby-docker'
def valid(src,sg):
    try:t=ast.parse(src);compile(t,'test_delivery.py','exec')
    except Exception:return False
    names={f.name for f in t.body if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef))}
    if sg:
        return {'build_cases','check_case'}<=names and any(getattr(n,'id',None)=='target' or isinstance(n,ast.alias) and (n.asname or n.name)=='target' for n in ast.walk(t))
    return any(n.startswith('test_') for n in names) or any(isinstance(c,ast.ClassDef) and c.name.startswith('Test') and any(getattr(m,'name','').startswith('test_') for m in c.body) for c in t.body)
class Box(BaseSandbox):
    def __init__(self,row,p,sg):
        self.p=p;self.sg=sg;self.lock=threading.RLock();self.n=0;self.cid='da-'+uuid.uuid4().hex
        root=row['root'];paths=[root,root+'/src','/tmp']
        opts=['--name',self.cid,'--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--user=65534:65534','--pull=never','--rm','--entrypoint','sleep','-w',root,'-v',str(Path('.private/bin').resolve())+':/toolbin:ro']
        for d in ['/tmp','/large_tool_results','/conversation_history','/var/tmp']:opts+=['--tmpfs',d+':rw,mode=1777']
        for b in row.get('builds',[]):opts+=['-v',b]
        if 'repo' in row:
            opts+=['-v',row['repo']+':/workspace:ro','-v',str(Path('.deps').resolve())+':/deps:ro']
            paths.append('/deps')
            for i,m in enumerate(row['mounts']):
                assert Path(m).resolve().is_relative_to('/root/lby-docker/minireq-142212') and Path(m).is_dir()
                paths.append('/libraries/'+str(i));opts+=['-v',m+':'+paths[-1]+':ro']
        path=str(Path(row['python']).parent)+':' if 'python' in row else ''
        opts+=['-e','PATH='+path+'/toolbin:/usr/local/bin:/usr/bin:/bin','-e','PYTHONPATH='+':'.join(paths),'-e','HOME=/tmp','-e','MPLBACKEND=Agg','-e','PYTHONDONTWRITEBYTECODE=1','-e','PYTHONHASHSEED=0']
        r=docker('run','-d',*opts,row['image'],'infinity')
        if r.returncode:raise RuntimeError(r.stderr.decode()[-400:])
        for b in row.get('builds',[]):
            assert not docker('exec','-u','0',self.cid,'chmod','-R','a+rwX',b).returncode
            assert not self.raw('python','-c',"""import os,sys,shutil,tempfile
for folder,_,files in os.walk(sys.argv[1]):
    for name in files:
        f=os.path.join(folder,name)
        if name.endswith('.py') and not os.path.islink(f):
            fd,tmp=tempfile.mkstemp(dir=folder);os.close(fd)
            shutil.copy2(f,tmp);os.replace(tmp,f)
""",b).returncode
        save(p/'workspace.json' ,dict(container=self.cid,root=root,image=row['image']))
    @property
    def id(self):return self.cid
    def raw(self,*cmd,stdin=None):return docker('exec','-i',self.cid,*cmd,stdin=stdin)
    def snapshot(self):
        q=self.raw('bash','-c','test -f /tmp/test_delivery.py && test ! -L /tmp/test_delivery.py && cat /tmp/test_delivery.py')
        return q.stdout if not q.returncode else b''
    def execute(self,command,*,timeout=None):
        with self.lock:
            self.n+=1;p=self.p/'exec'/str(self.n);t=time.time()
            cmd=['bash','-s']
            if timeout:cmd=['timeout',str(timeout)]+cmd
            before=hashlib.sha256(self.snapshot()).hexdigest()
            r=self.raw(*cmd,stdin=command.encode())
            src=self.snapshot()
            save(p/'event.json',dict(before=before,cmd=command,code=r.returncode,start=t,end=time.time(),stdout=r.stdout.decode(errors='replace'),stderr=r.stderr.decode(errors='replace'),sha=hashlib.sha256(src).hexdigest()))
            (p/'test.py').write_bytes(src)
            if src and valid(src,self.sg):
                if not (self.p/'draft.py').exists():(self.p/'draft.py').write_bytes(src)
                (self.p/'last.py').write_bytes(src)
            return ExecuteResponse(output=(r.stdout+r.stderr).decode(errors='replace'),exit_code=r.returncode)
    def upload_files(self,files):
        import base64
        return [FileUploadResponse(path=k,error=None if not self.execute('mkdir -p '+shlex.quote(str(Path(k).parent))+' && echo '+shlex.quote(base64.b64encode(v).decode())+'|base64 -d >'+shlex.quote(k)).exit_code else 'permission_denied') for k,v in files]
    def download_files(self,paths):
        out=[]
        for k in paths:
            r=self.raw('cat','--',k)
            out.append(FileDownloadResponse(path=k,content=r.stdout if not r.returncode else None,error='file_not_found' if r.returncode else None))
        return out
    def close(self):
        r=docker('rm','-f',self.cid)
        save(self.p/'cleanup.json',dict(rc=r.returncode))
    # Hold the existing workspace lock for the whole read-modify-write operation.
    def write(self,file_path,content):
        with self.lock:return super().write(file_path,content)
    def edit(self,file_path,old_string,new_string,replace_all=False):
        with self.lock:return super().edit(file_path,old_string,new_string,replace_all)
