from relations import *
check()
for k in ['demo','demo__sg']:
    p=Path('.smoke',k)
    root=Path('.smoke/empty').resolve();root.mkdir(exist_ok=True,parents=True)
    envs[k]=dict(envs[keys[-1]],repo=str(root),mounts=[])
    data[k]=dict(entries=['fixture_x.py:scale'],text='Return twice the argument.',signatures=['scale(x)'])
    env=Repo(k,p)
    try:
        put(env,'fixture_x.py','def scale(x):return 2*x')
        src='from fixture_x import scale as target\n'+('def test_one(): assert target(1)>0\ndef test_two(): assert target(2)==4' if k=='demo' else "def build_cases():return [dict(args=(x,),kwargs={}) for x in [1,2]]\ndef check_case(c):assert target(*c['args'])>0")
        t=observe(k,env,src)
        print(t)
        rows=join([dict(id=0,quoted=True,left={'x':1},right={'x':2},kind='change')],t)
        assert rows[0]['bindings'][0]['agrees']
        c=[{'to':0,'from':1,'op':'return','value':4,'basis':data[k]['text'],'reason':'2 != 4','verdict':'forbid'}]
        assert challenge(k,env,src,t,c)[0]['status']=='weak'
        fixed=src.replace('target(1)>0','target(1)==2').replace("target(*c['args'])>0","target(*c['args'])==2*c['args'][0]")
        assert challenge(k,env,fixed,t,c)[0]['status']=='rejected'
        print(k,'OK')
    finally:env.cleanup()
