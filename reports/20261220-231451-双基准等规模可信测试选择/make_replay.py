from pathlib import Path
s=Path('te_replay.py').read_text()
s=s.replace("conf=P('repair/out')/k/'mounts.json'", """r=meta_index[k];folder=P(r.get('logs',''))
 conf=folder/'mounts.json'
 if (folder/'settings.json').exists():
  settings=json.loads((folder/'settings.json').read_text())
  assert not settings['paths'] and all(v=='-e' or v.split('=')[0] in ['PYTEST_PLUGINS','PYTEST_ADDOPTS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'] for v in settings['options'])
  cmd+=settings['options']
 if (folder/'py310').exists():
  rt=next(P('/root/lby-docker/tex-repair/python').glob('cpython-3.10.*/bin/python3.10')).parent.parent
  cmd+=['-v',str(rt)+':/opt/py:ro','-e','PATH=/opt/py/bin:/usr/local/bin:/usr/bin:/bin']
 if (folder/'expat').exists():cmd+=['-v','/usr/lib/x86_64-linux-gnu/libexpat.so.1.6.11:/opt/libs/libexpat.so.1:ro','-e','LD_LIBRARY_PATH=/opt/libs']
 setup=''
 if (folder/'compile.sh').exists():setup=(folder/'compile.sh').read_text().strip()
 if (folder/'setup_telethon').exists():setup='python setup.py gen tl errors'
 if setup:paths.insert(0,'/tmp/work')""")
s=s.replace('raw=sp.check_output(cmd',"""if setup:
  script=cmd.pop()
  cmd=cmd[:-3]+['sh','-c','mkdir /tmp/work && cp -R /app/. /tmp/work/ && cd /tmp/work && '+setup+' >/tmp/build.log || exit 2; exec python -B -c "$1"','run',script]
 raw=sp.check_output(cmd""")
s=s.replace("if '--check' in sys.argv:pool=", "meta_index={v['task']:v for v in json.load(open('lite517/merged.json'))}\nif '--check' in sys.argv:pool=")
s=s.replace("with cf.ThreadPoolExecutor(5)","pool={k:v for k,v in pool.items() if k in set(json.load(open(D/'重跑列表-12-20.json')))}\nwith cf.ThreadPoolExecutor(4)")
Path('rerun.py').write_text(s)
