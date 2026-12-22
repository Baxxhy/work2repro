from model import *
import restore_env,evaluate_te as te,concurrent.futures as cf
te.B=Path(os.environ['B'])
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
inputs=read('.cache/input.json')
sg=read('.cache/sealed.json')
images=read('mounts.json')
data=read(te.B/'data.json')
te.dataset={i:{'base_commit':t['base_commit']} for i,t in enumerate(data) if t}
tags={(n,i):keys for n,i,_,keys in read(te.B/'tasks.json')}
def pull(k):
    n,i=map(int,k.split('-'))
    meta=te.dataset[n]
    docs=json.loads(data[n]['documentation'])
    assert inputs[k]['entries']==tags[n,i]
    assert inputs[k]['text']=='\n\n'.join(t+'\n'+docs[t] for t in tags[n,i] if t in docs)
    base=Path('.cache/repos',k).absolute()
    base.mkdir(parents=True,exist_ok=True)
    repo=base/'repo'
    if not repo.is_dir():
        _,repo=next(te.commands(k,base))
        assert not (repo/'.git').exists()
        restore_env.install_metadata(repo)
    mounts=[p.replace("/root/lby-docker/","/root/lby-docker/minireq-142212/") for p in images[k]]
    return k,dict(root='/workspace',image=runtime,commit=meta['base_commit'],mounts=mounts,repo=str(repo))
runtime=subprocess.check_output(['docker','image','inspect',te.IMAGE,'--format','{{.Id}}'],text=True).strip()
with cf.ThreadPoolExecutor(6) as ex:
    all_env=sg|dict(ex.map(pull,images))
assert set(all_env)==set(inputs)==set(Path('sample.txt').read_text().split()) and len(inputs)==40
save('.cache/env.json',all_env)
save('清单-12-22.json',{k:dict(repo=v['repo'],benchmark=v['benchmark'],entries=v['entries'],requirement=hashlib.sha256(v['text'].encode()).hexdigest(),**{a:b for a,b in all_env[k].items() if a in ['image','commit','source']}) for k,v in inputs.items()})
