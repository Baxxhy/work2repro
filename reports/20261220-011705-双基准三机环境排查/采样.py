"""只读采集。由本机经 ssh 传入脚本，输出仅保留基准的非敏感字段。"""
import json, os, platform, re, shutil, subprocess as sp, sys, hashlib
from pathlib import Path as P
from collections import Counter
from datetime import datetime, timedelta, timezone

host=sys.argv[1]
home=P.home()
base=home/'Baxxhy/BugReproduce'
os.chdir(base)
def read(path):
    return json.loads(P(path).read_text())
def sha(b):
    return hashlib.sha256(b).hexdigest()
def call(args,**kw):
    return sp.check_output(args,text=True,stderr=sp.DEVNULL,timeout=300,**kw).strip()
def patchset(p):
    a=read(p/'official_predictions.json')
    return {x['instance_id']:sha(x['model_patch'].encode()) for x in a}
def index(rows):
    return {x['instance_id']: x['base_commit'] for x in rows}
mem={a:int(b)//1024 for a,b in re.findall(r'(MemTotal|MemAvailable):\s+(\d+)',P('/proc/meminfo').read_text())}
out=dict(time=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),os=platform.freedesktop_os_release()['VERSION_ID'],kernel=platform.release(),cpu=len(os.sched_getaffinity(0)),mem_MiB=mem,free_GiB=shutil.disk_usage(home).free>>30,python=platform.python_version(),context=call(['docker','context','show']))
conda=home/('anaconda3' if host=='qmx' else 'miniconda3')/'envs'
pythons=[conda/'icore',conda/'swtbench',{'local':conda/'tdd','qmx':conda/'tddbench','4x3090':base/'.venvs/tddbench'}[host]]
out['python_envs']={}
for p in pythons:
    if (p/'bin/python').exists():
        out['python_envs'][p.name]=call([str(p/'bin/python'),'-IB','-c','import sys,docker;print(sys.version.split()[0],docker.__version__)'])
socket='/run/mutate-docker.sock'
if host=='qmx':
    socket='/run/user/%s/docker.sock'%os.getuid()
sockets=[socket]+(['/run/codex-swt276.sock'] if host=='4x3090' else [])
out['socket_exists']={str(n):P(x).is_socket() for n,x in enumerate(sockets)}
if P(socket).is_socket():
    env={k:v for k,v in os.environ.items() if k not in ('DOCKER_CONTEXT','DOCKER_HOST')}
    env['DOCKER_HOST']='unix://'+socket
    info=call(['docker','info','--format','{{.ServerVersion}} {{.DockerRootDir}} {{.Driver}}'],env=env).split()
    assert info[1]==str(home/('.local/share/docker' if host=='qmx' else 'lby-docker'))
    out['docker']=dict(engine=info[0],driver=info[2],mode='api')
    tags=call(['docker','image','ls','--filter','reference=exec.eval.x86_64.*:latest','--filter','reference=sweb.eval.x86_64.*:latest','--no-trunc','--format','{{.Repository}}:{{.Tag}} {{.ID}}'],env=env)
    images=dict(line.split() for line in tags.splitlines() if line.startswith(('exec.eval.x86_64.','sweb.eval.x86_64.')))
else:
    assert host=='4x3090'
    out['docker']=dict(mode='offline-index')
    repos=read(home/'lby-docker/image/overlay2/repositories.json')['Repositories']
    images={t:v for repo,m in repos.items() if repo.startswith(('exec.eval.x86_64.','sweb.eval.x86_64.')) for t,v in m.items()}
out['images']={t:v for t,v in images.items() if t.endswith(':latest')}
out['wheel_roman']=(base/'brt6/runtime/wheels/roman-3.3-py2.py3-none-any.whl').is_file()
out['swt']=index(read('brt6/data/official/swt276_official_eval.json'))
tfile='brt6/Tait/data/tdd/official.json' if host=='local' else 'TDD-Bench-Verified/TDD_Bench.json'
out['tdd']=index(read(tfile))
swt=P('brt6/evaluation/vendor/swtbench/src')
tdd=P('TDD-Bench-Verified/tddbench/harness') if host=='qmx' else P('tait_tdd_ablation_20261217/brt6/Tait/vendor/TDD-Bench-Verified/tddbench/harness' if host=='4x3090' else 'brt6/Tait/vendor/TDD-Bench-Verified/tddbench/harness')
def tree(p):
    return sha(json.dumps({str(x.relative_to(p)):sha(x.read_bytes()) for x in sorted(p.rglob('*.py'))},sort_keys=True).encode()) if p.exists() else None
out['code']={'swt_src':tree(swt),'tdd_harness':tree(tdd)}
if host=='4x3090':
    run=P('tait_tdd_ablation_20261217/brt6/results/runs/gpt54mini_tdd449_wo_delta_hints_flex_r5')
    progress=read(run/'progress.json')
    out['errors']={}
    for i,v in progress['errors'].items():
        log=(run/'runtime'/i/'official_generation_container_build.log').read_text(errors='replace')
        if 'timed out after 120 seconds' in v and 'reset --hard' in v:
            reason='git_reset_clean_120s'
        elif 'multiple compatible official containers' in log:
            reason='multiple_containers'
        elif 'requests.exceptions.SSLError' in log and 'raw.githubusercontent.com' in log:
            reason='github_ssl'
        else: reason='unknown'
        out['errors'][i]=reason
    assert set(progress['completed_ids'])==set(out['tdd'])-set(out['errors'])
    out['completed']=progress['completed']
    out['validation']={a['instance_id']:a['image'] for a in read('swt-environments/validation_report.json') if a['status']=='PASS'}
if host=='qmx':
    ck=read('brt6_tdd_runtime/brt6/results/tdd449_safe_20260926/checks_summary.json')
    out['ready']={i:a['image_id'] for i,a in ck.items() if a['status']=='ready' and out['tdd'][i] in a['output']}
    e=P('brt6/results/runs/trait_claude_sonnet5_swt276_full_20260926_205909/evaluation')
    old=e/'formal_f2p'
    new=e/'error34_recovery_20260927_121728'
    a,b=[read(p/'official_report.json') for p in (old,new)]
    out['commits']=[read(p/'official_run_manifest.json')['official_commit'] for p in (old,new)]
    out['model_calls']=read(new/'recovery_status.json')['model_calls']
    out['old_success']=a['resolved_ids']
    out['recovery']={}
    h1,h2=patchset(old),patchset(new)
    assert set(h2)==set(a['error_ids']) and not b['error_ids']
    for i in sorted(h2):
        logs='\n'.join(x.read_text(errors='replace') for x in (old/'official_workspace/run_instance_swt_logs').glob('*/*/'+i+'/run_instance.log'))
        reason='roman_wheel' if 'Offline dependency wheel missing:' in logs and 'roman-3.3' in logs else 'image_missing' if 'cached official image missing:' in logs else 'unknown'
        out['recovery'][i]=[reason,h1[i],h2[i],i in b['resolved_ids']]
    assert set(a['resolved_ids'])|set(b['resolved_ids'])==set(read(new/'merged_metrics276.json')['resolved_ids'])
    out['dec']={}
    for d in P('rq4_top3_flex_123_20261217/runs').glob('*/evaluation'):
        x=read(d/'official_report.json')
        out['dec'][d.parent.name]=[x['total_instances'],x['error_ids'],[i for i,h in patchset(d).items() if h==sha(b'')]]
print(json.dumps(out))
