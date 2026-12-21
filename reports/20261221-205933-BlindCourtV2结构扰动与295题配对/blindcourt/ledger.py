import ast
from .matrix import compile_spec,query,z

def tree(source):
    return compile(source,'<case>','exec',ast.PyCF_ONLY_AST)

def decode(source,sg):
    nodes=tree(source).body
    defs={n.name:n for n in nodes if isinstance(n,ast.FunctionDef)}
    prefix=[];cases={};obs=''
    lines=source.splitlines()
    for n in nodes:
        if not isinstance(n,ast.FunctionDef):
            prefix.append(ast.unparse(n));continue
        if n.name=='observe_q':
            obs=ast.unparse(n);continue
        if sg and n.name.startswith('make_'):continue
        if not n.name.startswith('test_'):
            prefix.append(ast.unparse(n));continue
        make=defs.get('make_'+n.name[5:])
        if sg and make is None:continue
        code=ast.unparse(n)
        if sg:code=ast.unparse(make)+'\n'+code
        if any(isinstance(a,ast.Call) and ast.unparse(a.func).split('.')[-1] in ('skip','xfail','importorskip','exit') for a in ast.walk(n)):continue
        x={}
        for line in lines[max(0,n.lineno-2):n.lineno+1]:
            if '# state:' not in line:continue
            for part in line.partition('# state:')[2].split(','):
                k,_,v=part.partition('=')
                if v.strip().lower() in ('true','false'):x[k.strip()]=v.strip().lower()=='true'
        cases[n.name]=dict(id=n.name,source=code,x=x)
    if not cases:raise ValueError('no test functions or missing make_NAME partner')
    if obs and any('observe_q' in c['source'] for c in cases.values()):prefix.append(obs)
    return '\n'.join(prefix),cases,obs

def assemble(pre,cases,sg):
    if not cases:raise ValueError('empty suite')
    lines=[pre]+[c['source'] for c in cases.values()]
    if sg:
        lines.extend(['_dispatch = {}','def build_cases():','    cases = []'])
        for n in cases:
            lines.extend(['    raw = make_'+n[5:]+'()',"    item = dict(args=tuple(raw['args']), kwargs=dict(raw['kwargs']))",
                          '    _dispatch[id(item)] = '+n,'    cases.append(item)'])
        lines.extend(['    return cases','def check_case(case):','    return _dispatch[id(case)](case)'])
    code='\n'.join(lines)+'\n'
    compile(code,'<suite>','exec')
    return code

def exception_gap(c,text):
    for n in ast.walk(tree(c['source'])):
        if isinstance(n,ast.Call) and ast.unparse(n.func).split('.')[-1]=='raises':
            if not n.args:return True
            for exc in getattr(n.args[0],'elts',[n.args[0]]):
                if ast.unparse(exc).split('.')[-1] not in text:return True
    return False

def verdict(spec,text,x,r):
    try:
        p,q,d,rules,_,phi=compile_spec(spec,text)
        if set(x)!=set(p):return None
        bound=z.And(*[v==x[k] for k,v in p.items()])
        if query(d,bound) is None:return 'Over-Constrained'
        if r.get('internal') and r['internal'] not in text:return 'Protected-F2P'
        if not r.get('observed') or r['status']!='reject':return None
        if query(bound,z.Or(*[a for a,b in rules])) is None:return None
        for vals in r['observed']:
            obs=z.And(bound,*[q[k]==v for k,v in vals.items() if k in q])
            if query(obs,phi) is None:return 'Protected-F2P'
            if query(obs,z.Not(phi)) is not None:return None
        return 'Over-Constrained'
    except Exception:return None

def label(r,c,text,spec,masked,mutants,audit):
    if r.get('binding'):return 'Broken-Setup'
    if not r.get('entered'):return 'Unreached-Target' if r.get('status')=='pass' else 'Broken-Setup'
    if exception_gap(c,text):return 'Over-Constrained'
    if not masked and r['status']!='pass':
        return verdict(spec,text,c.get('x',{}),r) or 'Unknown'
    if masked and audit in ('Vacuous','Over-Constrained'):return audit
    if mutants and (any(mutants) if masked else all(mutants)):return 'Vacuous'
    if mutants and not any(mutants) and (not masked or audit=='Aligned'):return 'Verified'
    return 'Clean-Reachable'

LOCK={'Protected-F2P','Verified'}
GOOD=LOCK|{'Clean-Reachable'}
BAD={'Over-Constrained','Broken-Setup','Unreached-Target','Vacuous'}
