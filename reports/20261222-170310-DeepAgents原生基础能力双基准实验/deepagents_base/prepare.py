from backend import *
guard()
envs=read('.private/env.json');sg=dict(json.loads(s) for s in Path('.private/sg.jsonl').read_text().splitlines())
assert len(sg)==20
envs.update(sg);save('.private/runtime.json',envs)
data=read('.private/input.json');locked=read('清单-12-22.json')
keys=Path('sample.txt').read_text().split()
assert set(keys)==set(data)==set(envs) and len(keys)==40
manifest=[]
for k in keys:
    t=data[k];v=envs[k]
    assert v['commit']==locked[k]['commit'] and hashlib.sha256(t['text'].encode()).hexdigest()==locked[k]['requirement']
    manifest.append(dict(task_id=k,benchmark=t['benchmark'],repository=t['repo'],repository_version=v['commit'],docker_image=v['image'],requirement_source='SG spec.text' if k in sg else 'TE documentation',requirement_sha256=locked[k]['requirement'],generation_workspace=v['root'],evaluation_configuration='reference + target + siblings' if k in sg else 'Base + Head pytest'))
save('manifest.json',manifest)
save('experiment_config.json',dict(name='DeepAgents-Base',model='gpt-6-luna',reasoning_effort='medium',limits='framework defaults',smoke=keys[:2]+keys[20:22],workers=10,draft='first syntactically compilable post-command snapshot containing a top-level test or Test class with test method for TE, or build_cases, check_case and target symbol for SG; no scoring',final='normal last file; abnormal last valid; no hidden feedback',start='2026-12-22 17:03:10 Asia/Shanghai'))
