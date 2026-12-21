import ast
from textwrap import indent

def tree(source):
    return compile(source,'<case>','exec',ast.PyCF_ONLY_AST)

def check_case(c,sg,text,spec=None):
    if not c['id'].isidentifier() or not c['id'].startswith('test_'):raise ValueError('id')
    code=c['body']
    root=tree('def case():\n'+indent(code,'    '))
    if len(root.body)!=1:raise ValueError('case escaped')
    for node in ast.walk(root):
        if isinstance(node,ast.Call):
            name=ast.unparse(node.func).split('.')[-1]
            if name in ('skip','xfail','exit','importorskip'):raise ValueError('disabled case')
            if name=='raises':
                q=c.get('exception_quote','')
                if not q or q not in text or not node.args or ast.unparse(node.args[0]).split('.')[-1] not in q:
                    raise ValueError('exception not documented')
    if sg:compile(c['make'],'<make>','eval')
    if spec:
        from .matrix import compile_spec,query,z
        p,q,d,rules,_,phi=compile_spec(spec,text)
        x=c['x'];j=c['rule']
        if set(x)!=set(p) or any(type(a)!=bool for a in x.values()) or not 0<=j<len(rules):raise ValueError('unbound')
        if query(d,phi,rules[j][0],*[v==x[k] for k,v in p.items()]) is None:raise ValueError('undefined or inactive')

def assemble(pre,cases,sg):
    if not cases:raise ValueError('no cases')
    lines=[pre]
    if sg:
        lines+=['def build_cases():']
        for i,c in enumerate(cases):
            lines+=['    yield dict(('+c['make']+'), _slot='+str(i)+')']
        lines+=['def check_case(case):']
        for i,c in enumerate(cases):
            lines+=['    if case["_slot"] == '+str(i)+':',indent(c['body'],'        '),'        return']
    else:
        for c in cases:lines+=['def '+c['id']+'('+c.get('fixtures','')+'):',indent(c['body'],'    ')]
    source='\n'.join(lines)+'\n'
    compile(source,'<suite>','exec')
    return source

def label(obs,aware):
    def valid(r):
        return r and not r.get('invalid') and r.get('checked',0)>0 and r['checked']==r['injected'] and r['status'] in ('pass','reject','fail','error')
    real=obs.get('real')
    pair=[obs.get(m) for m in ('good','bad')]
    if real and not real.get('entered'):
        return 'Unreached-Target' if real['status']=='pass' else 'Broken-Setup'
    if not all(valid(r) for r in pair):
        if any(r and not r.get('entered') and r['status']!='pass' for r in pair):return 'Broken-Setup'
        if any(r and not r.get('entered') for r in pair):return 'Unreached-Target'
        return 'Unknown'
    if pair[0]['status']!='pass':return 'Over-Constrained'
    if pair[1]['status']=='pass':return 'Vacuous'
    if aware and real and real['status'] in ('reject','fail') and obs.get('violation'):return 'Protected-F2P'
    return 'Verified'

def merge(old,new,previous,current):
    if previous in ('Protected-F2P','Verified'):return old
    if current in ('Verified','Protected-F2P'):return new
    if previous in ('Broken-Setup','Unreached-Target') and current=='Unknown':return new
    return old
