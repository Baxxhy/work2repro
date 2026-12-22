from pathlib import Path
import os,subprocess,json
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
data=json.load(open('.private/runtime.json'))
for k,r in data.items():
 if 'repo' in r:continue
 root=r['root']
 res=subprocess.run(['docker','run','--rm','--read-only','--network=none','--entrypoint','find',r['image'],'/testbed/build','/root/my_repo/build','-name','build.ninja','-type','f'],capture_output=True,text=True)
 r['builds']=sorted({str(Path(s).parent) for s in res.stdout.splitlines() if s.startswith(('/testbed/build/','/root/my_repo/build/'))})
 if r['builds']:print(k,r['builds'])
Path('.private/live.json').write_text(json.dumps(data))
