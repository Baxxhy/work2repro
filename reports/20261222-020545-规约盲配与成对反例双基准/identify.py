"""Blind matching. Only a Boolean AST, never generated Lean source, enters the compiler."""
import ast,itertools,random,hashlib,subprocess,json,os,tempfile
from pathlib import Path
from plan import public,read,folder,ask,save

def expr(s,n):
    def convert(x):
        if isinstance(x,ast.Name) and x.id in ['p'+str(i) for i in range(n)]:return x.id
        if isinstance(x,ast.Constant) and type(x.value)==bool:return str(x.value).lower()
        if isinstance(x,ast.UnaryOp) and isinstance(x.op,ast.Not):return '(!'+convert(x.operand)+')'
        if isinstance(x,ast.BoolOp):
            return '('+(' && ' if isinstance(x.op,ast.And) else ' || ').join(map(convert,x.values))+')'
        raise ValueError('unsupported expression')
    return convert(ast.parse(str(s).strip(),mode='eval').body)

def table(spec):
    n=len(spec['features'])
    if not 1<=n<=8:raise ValueError('unexpected feature count')
    env=' '.join(f'p{i}' for i in range(n))
    body=[expr(spec.get('domain',True),n)]+[expr(r[v],n) for r in spec['rules'] for v in ('yes','no')]
    rows=list(itertools.product([False,True],repeat=n))
    apply=['row '+' '.join(str(b).lower() for b in x) for x in rows]
    src='def row ('+env+' : Bool) : List Bool := ['+', '.join(body)+']\n#eval IO.println ("TABLE=" ++ reprStr ['+',\n'.join(apply)+'])\n'
    lean=Path(os.environ.get('LEAN_BIN','.tools/lean-4.19.0-linux/bin/lean')).absolute()
    with tempfile.TemporaryDirectory() as path:
        Path(path,'Check.lean').write_text(src)
        p=subprocess.run([lean,'-j1','Check.lean'],cwd=path,capture_output=True,text=True,timeout=55)
        if p.returncode: raise RuntimeError(p.stdout[-300:]+p.stderr[-160:])
        truth=json.loads(p.stdout.split("TABLE=",1)[1])
    out=[]
    for x,v in zip(rows,truth,strict=True):
        if v[0]:
            out.append(dict(bits=''.join('1' if b else '0' for b in x),
                 answers=[['?','N','Y','!'][2*int(a)+int(b)] for a,b in zip(v[1::2],v[2::2])]))
    return out

def distinguish(t):
    if not t:return []
    pairs=list(itertools.combinations(range(len(t[0]['answers'])),2))
    def mask(r):
        return sum(1<<j for j,(a,b) in enumerate(pairs) if r['answers'][a]!=r['answers'][b])
    best={0:[]}
    for r in t:
        for old,l in list(best.items()):
            k=old|mask(r)
            if k not in best or len(best[k])>len(l)+1:best[k]=l+[r]
    return best[max(best)] or [t[0]]

MATCH="""Match anonymous behavior columns to standalone sentence meanings.
You have no access to the rules or original requirements. Each bit of bits corresponds
to one feature in order. Columns report whether that sentence alone requires event Y,
forbids it N, leaves it unspecified ?, or conflicts !. Do not equate ? with N.
Return {"matches":[[sentence indices fitting column 0],[...],[...]],"reason":"specific distinction",
"translations":[{"yes":"...","no":"..."},...]} using 0-based indices. Empty or multiple matches
are valid. Translate each SENTENCE in sentence order independently over p0,p1,... with only
True,False,and,or,not,parentheses. Use these fresh rules to clarify differences."""

def identify(k):
    root=folder(k)
    spec=ask_spec(k)
    rules=spec['rules']
    assert len(rules)==3
    t=table(spec)
    rng=random.Random(hashlib.sha256(k.encode()).hexdigest())
    a,b=list(range(3)),list(range(3))
    rng.shuffle(a);rng.shuffle(b)
    evidence=distinguish(t)
    payload=dict(event=spec['event'],features=spec['features'],sentences=[rules[i]['text'] for i in a],
        scenarios=[dict(bits=r['bits'],columns=[r['answers'][i] for i in b]) for r in evidence])
    m=ask(root,2,MATCH,payload)
    targets=m['matches'][b.index(0)]
    exact=targets==[a.index(0)]
    cand=None
    if not exact:
        try:
            new=m['translations'][a.index(0)]
            t2=table(dict(spec,rules=[new]))
            delta=[dict(bits=r['bits'],before=r['answers'][0],after=s['answers'][0])
                     for r,s in zip(t,t2) if r['answers'][0]!=s['answers'][0]]
            if delta and not any('!' in r['answers'] for r in t2):
                cand=dict(translation=new,differences=delta[:6])
        except (KeyError,TypeError,IndexError,ValueError,SyntaxError):pass
    rec=dict(anonymous=payload,order=[a,b],matched=exact,answers=m,proposal=cand,lean_rows=t)
    save(root/'match.json',rec)
    return dict(entry=spec['entry'],quote=spec['quote'],event=spec['event'],features=spec['features'],
        domain=spec['domain'],primary=rules[0],recheck=cand,identified=exact,
        contrast=[dict(bits=r['bits'],answer=r['answers'][0]) for r in evidence])

def ask_spec(k):
    from plan import SPEC
    return ask(folder(k),1,SPEC,public(k))
