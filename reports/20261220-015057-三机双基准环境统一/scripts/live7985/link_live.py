"""Temporary live access for the pinned 7985 reference test only. No cached responses."""
import os,threading,socket,subprocess,urllib.parse,base64,shlex,contextlib

# Runs inside the isolated test container. Multiplex requests through docker exec stdin/stdout.
INSIDE=r'''
import socket,threading,base64,sys
clients={}
lock=threading.Lock()
def send(i,data):
 with lock:
  print(i,base64.b64encode(data).decode(),flush=True)
def handle(i,c):
 try:
  while True:
   data=c.recv(24576)
   if not data:break
   send(i,data)
 except OSError:pass
 finally:
  send(i,b'')
  clients.pop(i,None)
  c.close()
def accept():
 for i in range(1,101):
  c,_=server.accept()
  c.settimeout(40)
  clients[i]=c
  threading.Thread(target=handle,args=(i,c),daemon=True).start()
server=socket.socket()
server.bind(('127.0.0.1',18573))
server.listen(20)
threading.Thread(target=accept,daemon=True).start()
print('READY',flush=True)
for line in sys.stdin:
 i,msg=line.rstrip('\n').split(' ',1)
 c=clients.get(int(i))
 if c:
  try:
   if msg:c.sendall(base64.b64decode(msg))
   else:c.shutdown(socket.SHUT_RDWR)
  except OSError:pass
'''
def live(proc):
 proxies=[urllib.parse.urlsplit(os.environ[k]) for k in ('https_proxy','http_proxy')]
 assert all(p.hostname in ('localhost','127.0.0.1') and p.scheme=='http' and p.port and not p.username for p in proxies)
 lock=threading.Lock()
 connections={}
 pending={}
 def send(i,b):
  with lock:
   if proc.poll() is None:
    try:
     proc.stdin.write(i+b' '+base64.b64encode(b)+b'\n')
     proc.stdin.flush()
    except (BrokenPipeError,ValueError):pass
 def read(i,c):
  try:
   while True:
    b=c.recv(24576)
    if not b:break
    send(i,b)
  except OSError:pass
  finally:
   send(i,b'')
   c.close()
 for line in proc.stdout:
  i,msg=line.rstrip(b'\n').split(b' ',1)
  b=base64.b64decode(msg,validate=True)
  if not b:
   c=connections.pop(i,None)
   if c:c.close()
   pending.pop(i,None)
   continue
  if i not in connections:
   b=pending.get(i,b'')+b
   if len(b)>8192:raise ValueError('oversize headers')
   if b'\r\n\r\n' not in b:
    pending[i]=b
    continue
   pending.pop(i,None)
   method,url,version=b.split(b'\r\n')[0].decode('ascii').split()
   assert b.endswith(b'\r\n\r\n') and b.count(b'\r\n\r\n')==1
   if method=='CONNECT' and url in ('www.google.com:443','www.w3.org:443','www.sphinx-doc.org:443'):
    p=proxies[0]
   elif method=='GET' and url=='http://www.sphinx-doc.org/en/1.7/intro.html':
    p=proxies[1]
    b=b.rstrip(b'\r\n')+b'\r\nConnection: close\r\n\r\n'
   else:
    send(i,b'')
    continue
   print(method,url,flush=True)
   c=socket.create_connection((p.hostname,p.port),timeout=30)
   connections[i]=c
   threading.Thread(target=read,args=(i,c),daemon=True).start()
  try:connections[i].sendall(b)
  except OSError:send(i,b'')
@contextlib.contextmanager
def runtime(cid,host):
 assert len(cid)==64 and all(x in '0123456789abcdef' for x in cid)
 endpoint='unix:///run/user/1006/docker.sock' if host=='qmx' else 'unix:///run/mutate-docker.sock'
 cmd=['docker','--host',endpoint,'exec','-i',cid,'/opt/miniconda3/envs/testbed/bin/python','-u','-c',INSIDE]
 if host!='local':
  assert host in ('qmx','4x3090')
  cmd=['ssh','-T','-o','ClearAllForwardings=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',host,shlex.join(cmd)]
 with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
  try:
   assert proc.stdout.readline()==b'READY\n'
   t=threading.Thread(target=live,args=(proc,),daemon=True)
   t.start()
   yield
  finally:
   proc.stdin.close()
   proc.wait(timeout=15)
   t.join(timeout=5)
