"""Disjoint scorer. Freeze a task's two suites before using either benchmark version."""
import concurrent.futures as cf
import os,subprocess,time,csv,io,traceback
from pathlib import Path
from plan import save,read,tasks,folder
import evaluate_te as te
import restore_env as restore

def check_env():
    if os.environ.get('DOCKER_HOST')!='unix:///run/mutate-docker.sock' or subprocess.check_output(
            ['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()!='/root/lby-docker':
        raise RuntimeError('wrong docker server')

def init_te():
    te.B=Path(os.environ.get('B','/root/Baxxhy/work2/benchmarks/testexplora-local'))
    te.dataset=read(te.B/'data.json')
    te.CONTAINER=te.CONTAINER.replace('class Recorder:',"os.chdir('/tmp')\nclass Recorder:")
    restore.paths={k:restore.mounts(te.B,k,v) for k,v in read('mounts.json').items()}
    restore.tests={}
    Path('.cache/restored').mkdir(parents=True,exist_ok=True)

def scorete(k):
    restore.tests[k]=read(folder(k)/'delivery.json')
    restore.score(k)
    save(Path('.scores',k+'.json'),read(Path('.cache/restored',k+'.json')))

def scoresg(keys):
    save('.cache/locked.json',{k:read(folder(k)/'delivery.json') for k in keys})
    with open('.cache/sg.log','a') as f:subprocess.run(['python3','-Bu','remote_score.py'],check=True,stdout=f,stderr=f)

def collect():
    f=io.StringIO()
    w=csv.writer(f)
    w.writerow(['key','dataset','arm','requests_total','identified','pairs','pairs_ok','edited','eligible','clean','hit','strict'])
    for k in tasks():
        p=folder(k)
        sf=Path('.scores',k+'.json')
        if not sf.exists():continue
        audit=read(p/'audit.json')
        sg='__' in k
        for arm,vs in read(sf).items():
            ref,alt,ok=('gold',k.rsplit('_',1)[-1],'pass') if sg else ('head','base','passed')
            names={str(i) if sg else 'test_case_'+str(i) for i in range(3)}
            eligible=all(set(v['tests'])==names for v in vs.values())
            clean=all(vs[ref]['tests'].get(n)==ok for n in names)
            hit=any(vs[ref]['tests'].get(n)==ok and (vs[alt]['tests'].get(n) not in (None,ok) if sg
                     else vs[alt]['tests'].get(n)=='failed') for n in names)
            cross=any(any(t!=ok for t in v['tests'].values()) for a,v in vs.items() if a not in (ref,alt))
            probe=audit['before' if arm=='draft' else 'after']
            w.writerow([k,'SG' if sg else 'TE',arm,len(list(p.glob('[1-6].json'))),
                        read(p/'prepared.json')['contract']['identified'],len(probe),sum(x['ok'] for x in probe),
                        audit['edited'],eligible,clean,hit,eligible and clean and hit and not cross])
    dest=Path('逐题进度-12-22.csv')
    tmp=dest.with_suffix('.tmp');tmp.write_text(f.getvalue(),encoding='utf-8-sig');tmp.replace(dest)

def monitor():
    check_env();init_te()
    keys=tasks()
    with cf.ThreadPoolExecutor(5) as pool:
        todo={};tries={k:0 for k in keys}
        while True:
            for job in list(todo):
                if not job.done():continue
                try:job.result()
                except Exception:traceback.print_exc()
                del todo[job]
                collect()
            active=sum(todo.values(),[])
            ready=[k for k in keys if (folder(k)/'delivery.json').exists() and k not in active and tries[k]<2
                   and not Path('.scores',k+'.json').exists()]
            sg=[k for k in ready if '__' in k][:4]
            if sg and not any('__' in k for k in active):
                for k in sg:tries[k]+=1
                todo[pool.submit(scoresg,sg)]=sg
            for k in [k for k in ready if '__' not in k][:max(0,4-len(todo))]:
                tries[k]+=1
                todo[pool.submit(scorete,k)]=[k]
            if not ready and not todo and Path('.cache/generation.finished').exists():break
            time.sleep(4)
    collect()
    missing=[k for k in keys if not Path('.scores',k+'.json').exists()]
    save('.cache/scoring.finished',dict(missing=missing))
    print('missing',missing)
if __name__=='__main__':monitor()
