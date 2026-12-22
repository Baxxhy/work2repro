from probe import *
guard()
k=next(k for k in Path('sample.txt').read_text().split() if '__' not in k)
b=Box(read('.private/live.json')[k],Path('.toy'),False)
try:
    put(b,'requirement.txt',b'absolute value may have either sign')
    put(b,'law.py',b"""quote='absolute value may have either sign'
subject=abs
def points():
    yield 'one',(-1,),{},1
    yield 'two',(-2,),{},2
def verdict(a,k,y):return abs(y)==abs(a[0])
def alternatives(a,k,y):yield -y
""")
    put(b,'test_delivery.py',b"""def test_weak():assert abs(-1)>0
def test_strict():assert abs(-2)==2
""")
    for n in ('relations.py','bridge.py'):put(b,n,Path(n).read_bytes())
    for sel in ('','0bad','1good'):
        q=b.raw('env','SELECT='+sel,'python','/tmp/relations.py','original')
        print(q.stdout[-870:],q.stderr[-300:])
        d=json.loads(q.stdout.split(b'EVIDENCE=')[-1])
        assert list(d['status'].values())==['pass','reject' if sel=='1good' else 'pass']
        assert not sel or any(r.get('injected') for r in d['calls'])
finally:b.close()
