import json,subprocess,concurrent.futures as cf,os
from pathlib import Path
def cmd(*a):
 return subprocess.check_output(['docker',*a],text=True,stderr=subprocess.PIPE).strip()
assert cmd('info','--format','{{.DockerRootDir}}')=='/root/lby-docker'
data=json.load(open('.cache/images.json'))
excluding=json.load(open('.cache/exclude.json'))
def seal(k):
 row=data[k]
 script="""import os,json,sys
files=[p+'/'+n for p in ('/testbed','/root/my_repo') for n in json.loads(sys.argv[1]) if os.path.isfile(p+'/'+n)]
for p in files:
 if os.path.exists(p):os.remove(p)
print(len(files))"""
 if excluding[k]:
    cid=cmd('run','--network=none','--rm','-d','--entrypoint','sleep',row['image'],'300')
    try:
        count=cmd('exec',cid,row['python'],'-c',script,json.dumps(excluding[k]))
        if int(count):row['image']=cmd('commit',cid,'minireq-sealed142212:'+str(list(data).index(k)))
        print(k,count,flush=True)
    finally:cmd('rm','-f',cid)
with cf.ThreadPoolExecutor(5) as e:list(e.map(seal,data))
json.dump(data,open('.cache/sealed.json','w'))
