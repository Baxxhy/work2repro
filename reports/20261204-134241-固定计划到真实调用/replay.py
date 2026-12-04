import json,os,subprocess,sys,shutil,tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
p=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
mode=sys.argv[2]
tasks=json.loads((p/'tasks.json').read_text())
def run(job):
    t,suite,impl=job
    name=t['name']
    with tempfile.TemporaryDirectory() as temp:
        w=Path(temp)
        product=root/name/impl
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(product),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
        location=subprocess.check_output([sys.executable,'-c','import more_itertools as m;print(m.__file__)'],cwd=w,env=env,text=True)
        assert str(product) in location
        if mode=='history':
            shutil.copytree(root/name/suite/'tests',w/'tests')
            target='tests/test_more.py::'+t['class']
        else:
            prefix='cue-' if mode=='cue' else ''
            raw=(p/f'{prefix}{name}-{suite}.json').read_text()
            data,_=json.JSONDecoder().raw_decode(raw[raw.index('{'):])
            (w/'test_generated.py').write_text(data['source'])
            target='test_generated.py'
        extra=[]
        if mode=='trace':
            shutil.copy(p/'probe_plugin.py',w/'probe_plugin.py')
            env['PROBE_NAME']=name
            extra=['-p','probe_plugin']
        r=subprocess.run([sys.executable,'-m','pytest',*extra,'--disable-warnings','--junitxml=out.xml','-q','-c','/dev/null',target],env=env,cwd=w,capture_output=True,text=True,timeout=45)
        if not (w/'out.xml').exists(): raise RuntimeError(r.stderr[-900:])
        cases=[]
        for item in ET.parse(w/'out.xml').iter('testcase'):
            problem=next(iter(item),None)
            cases.append({'name':item.get('name'),'status':problem.tag if problem is not None else 'pass','detail':problem.get('message','')[:600] if problem is not None else ''})
        assert cases
        return dict(name=name,suite=suite,impl=impl,exit=r.returncode,cases=cases,calls=[json.loads(l) for l in (w/'calls.jsonl').read_text().splitlines()] if (w/'calls.jsonl').exists() else [])
jobs=[(t,s,i) for t in tasks for s in (('before','after') if mode=='history' else (1,2,3)) for i in ('before','after')]
with ThreadPoolExecutor(4) as ex: rs=list(ex.map(run,jobs))
(p/(mode+'.json')).write_text(json.dumps(rs,indent=2))
for r in rs: print(r['name'],r['suite'],r['impl'],len(r['cases']),[(c['name'],c['detail'][:80]) for c in r['cases'] if c['status']!='pass'][:5])
