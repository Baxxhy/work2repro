import json,subprocess,datetime,time
p=subprocess.Popen(['codex','app-server'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
def send(m,d,i):
 p.stdin.write(json.dumps(dict(method=m,params=d,id=i))+'\n');p.stdin.flush()
 for l in p.stdout:
  o=json.loads(l)
  if o.get('id')==i:return o.get('result',{})
try:
 send('initialize',dict(clientInfo=dict(name='deepagents_base',version='1.0')),1)
 p.stdin.write('{"method":"initialized"}\n');p.stdin.flush()
 s=send('account/rateLimits/read',{},2)
 for name in ('primary','secondary'):
  m=s.get('rateLimits',{}).get(name) or {}
  print(name,m.get('usedPercent'),m.get('windowDurationMins'),m.get('resetsAt'),datetime.datetime.fromtimestamp(m.get('resetsAt') or 0))
finally:p.terminate();p.wait()
