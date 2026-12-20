"""Python 3.10 and procps for memory_profiler 0.30, using its POSIX path."""
from engine4 import P,save,shutil,evaluate,json,sp
root=P('lite517')
k='1002-000'
d=root/'extra'/k
d.mkdir(parents=True,exist_ok=True)
for f in ['meta.json','test_generated.py']:shutil.copyfile(P('out')/k/f,d/f)
(d/'py310').touch()
options=['-v','/usr/bin/ps:/usr/bin/ps:ro','-e','LD_LIBRARY_PATH=/opt/pslib']
for line in sp.check_output(['ldd','/usr/bin/ps'],text=True).splitlines():
 if ' => /' not in line:continue
 name,_,path,*_=line.split()
 if name.startswith(('libc.','libdl.','libm.','libpthread.','librt.')):continue
 assert P(path).resolve().is_file() and '/' not in name
 options+=['-v',str(P(path).resolve())+':/opt/pslib/'+name+':ro']
save(d/'settings.json',dict(paths=[],options=options))
save(d/'mounts.json',['/root/lby-docker/tex-repair/site310'])
score=evaluate(d)
assert score['head'].keys()==score['base'].keys()==json.load(open(P('out')/k/'score.json'))['head'].keys()
for side in ['head','base']:
 log=(d/(side+'.log')).read_text()
 assert not any(x in log for x in ('error while loading shared libraries','get_memory_info','has no attribute \'getargspec\'','symbol lookup error'))
save(d/'score.json',score)
print(score['head'])
