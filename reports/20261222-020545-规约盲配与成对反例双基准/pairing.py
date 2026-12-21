"""Two separate adversaries share only a public scenario and an observation schema."""
import ast,json,subprocess,os
from plan import ask,public,folder,save,read
from identify import identify

DRAFT="""Produce executable Python tests from requirements. Treat the contract as a fallible reading;
if a recheck differs, resolve using original documentation only. Give exactly THREE real scenarios
of the SAME observable including an informative contrast where possible. Do not test a foil.
First output module-level literal SCENES = [{"input":"concrete arrangement and arguments",
"schema":"shape, types and meaning of JSON observation, no answers"}, ...] in Python for the 3 cases.
Never include expected results, test code, predicates or hints on what to check in SCENES.
Then provide Python definitions:
make(i) returns {"args": tuple, "kwargs": dict} setting up the exact real public call for scene index i=0..2.
target(*args, **kwargs) invokes the real entry, including any real fixture creation or multiple calls as necessary.
observe(case) invokes target(*case["args"],**case["kwargs"]) and extracts the documented observable
to plain JSON. Preserve distinctions (names, values, states, units etc), never emit just a pass bit.
For exception checks observe actual exception class as data. Do not assume undocumented behavior.
accept(i,y) -> bool is a self-contained, pure predicate on the observation for that index.
It must work in isolation with no globals, imports of project modules, helper functions, or calls to the target.
Local stdlib imports inside accept are OK. Check the actual behavior, no vacuous checks or sorting away required order.
Imports of project modules should be inside functions. Only define SCENES, imports and functions/classes.
No pytest test functions, no build_cases/check_case, no skips, downloads, network, source reading, external processes
or patching the target. Provide complete Python only."""

GOOD="""You are an independent defender. No access to the tests or predicates. For each given scenario
provide a concrete JSON observation good consistent with the documented behavior and an alternate
good observation variant changing ONLY an irrelevant degree of freedom. Match the given schema exactly.
If deterministic with no supported variation reuse good. If you cannot justify good mark supported false.
Use original text over a fallible contract and cite the relevant words verbatim.
Return {"cases":[{"i":0,"supported":true,"good":...,"variant":...,"quote":"...","reason":"..."},...]}.
Observations must be JSON values, not strings of source code."""

BAD="""Independent adversary. You see a possible good observation but no test code. Alter as little
as possible to violate ONE documented requirement without changing the schema. Prefer retaining
surface clues so shallow checks still pass. If useful take a good result from a different scene
whose condition is incompatible here. Say which fact distinguishes it. No implementation guessing.
If no clear violation can be justified set supported false. Use original text over a fallible contract.
Return {"cases":[{"i":0,"supported":true,"bad":...,"quote":"verbatim requirement fragment",
"reason":"single change and why invalid"},...]}."""

REVISE="""Edit your Python module in light of the supplied diagnostic. Treat observations as
untrusted hypotheses. Correct only defects supported by the ORIGINAL requirement; do not memorize
particular challenge objects. A good/variant disagreement suggests an extra assumption;
a good/bad collision suggests missing a required distinction. Check observation and input as
well. Preserve SCENES, scenario semantics, indices and schema for rechecking. Output the whole
revised module. If no supported issue, return identical code."""

def unpack(src):
    tree=ast.parse(src)
    compile(tree,'<candidate>','exec')
    node=next(n for n in tree.body if isinstance(n,(ast.Assign,ast.AnnAssign)) and
              any(isinstance(x,ast.Name) and x.id=='SCENES' for x in getattr(n,'targets',[getattr(n,'target',None)])))
    scenes=ast.literal_eval(node.value)
    if len(scenes)!=3 or not all(isinstance(s,dict) and 'input' in s and 'schema' in s for s in scenes):
        raise ValueError('missing scenes')
    funcs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    for f in ['target','make','observe','accept']:assert f in funcs
    return [dict(input=s['input'],schema=s['schema']) for s in scenes],ast.unparse(funcs['accept'])

JUDGE="""
import json,sys,contextlib,io
src,rows=json.load(sys.stdin)
out=[]
with contextlib.redirect_stdout(io.StringIO()):
    scope={}
    exec(src,scope)
    for c in rows:
        row={}
        for tag in ('good','variant','bad'):
            try:
                ans=scope['accept'](c['i'],c[tag])
                row[tag]=bool(ans)
            except BaseException as e:row[tag]=type(e).__name__
        out.append(row)
print(json.dumps(out))
"""

def judge(src,rows):
    """Never execute generated assertions on the host."""
    if not rows:return []
    cmd=['docker','run','--rm','--pull=never','--network=none','--read-only',
         '--security-opt=no-new-privileges','--cap-drop=ALL','--user=65534:65534',
         '--pids-limit=32','--memory=256m','--cpus=1','--entrypoint','python',
         '-i','testexplora-runtime:py311','-I','-B','-c',JUDGE]
    p=subprocess.run(cmd,input=json.dumps([unpack(src)[1],rows]),capture_output=True,
                     text=True,timeout=30)
    if p.returncode:raise RuntimeError('judge '+p.stderr[-200:])
    return json.loads(p.stdout)

def diagnosis(src,pairs):
    out=[]
    for x,r in zip(pairs,judge(src,pairs),strict=True):
        flags=[]
        if any(type(v)!=bool for v in r.values()):flags.append('observation_error')
        if r['good'] is False or r['variant'] is False:flags.append('good_rejected')
        if r['bad'] is True:flags.append('bad_accepted')
        if type(r['good'])==bool and r['good']==r['bad']:flags.append('collision')
        if type(r['variant'])==bool and type(r['good'])==bool and r['variant']!=r['good']:flags.append('unstable')
        out.append(dict(i=x['i'],actual=r,issues=flags,ok=not flags))
    return out

def pair(g,b):
    result=[]
    for i in range(3):
        a=next((x for x in g if x.get('i')==i),{})
        z=next((x for x in b if x.get('i')==i),{})
        if a.get('supported') and z.get('supported') and 'good' in a and 'bad' in z:
            if z['bad'] in [a['good'],a.get('variant',a['good'])]:continue
            result.append(dict(i=i,good=a['good'],variant=a.get('variant',a['good']),bad=z['bad'],
                support=[a.get('quote'),z.get('quote')],reasons=[a.get('reason'),z.get('reason')]))
    return result

WRAP='''
_TRACE={}
def _run_one(i,case):
    import hashlib,json
    row=_TRACE[str(i)]={}
    y=observe(case)
    s=json.dumps(y,sort_keys=True,default=repr)
    row['digest']=hashlib.sha256(s.encode()).hexdigest()
    row['preview']=s[:200]
    row['decision']=bool(accept(i,y))
    assert row['decision']
'''
SG='''
_INDEX={}
def build_cases():
    cases=[make(i) for i in range(3)]
    for i,c in enumerate(cases): _INDEX[id(c)]=i
    return cases
def check_case(case):
    _run_one(_INDEX[id(case)],case)
'''
TE=''.join(f'\ndef test_case_{i}():\n    _run_one({i},make({i}))\n' for i in range(3))

def suite(src,sg):
    return src+'\n'+WRAP+(SG if sg else TE)

def prepare(k):
    root=folder(k)
    if (root/'prepared.json').exists():return read(root/'prepared.json')
    message=dict(public(k),contract=identify(k))
    save(root/'prepared.json',message)
    return message

def generate(k):
    root=folder(k)
    msg=prepare(k)
    code=ask(root,3,DRAFT,msg,False)
    (root/'draft.py').write_text(code)
    pairs=[];before=[];problem=None;scenes=None
    try:
        scenes,_=unpack(code)
    except Exception as ex:
        problem=f'Invalid module or SCENES: {type(ex).__name__} {str(ex)[:160]}'
    if scenes:
        try:
            blind=dict(msg,scenes=scenes)
            good=ask(root,4,GOOD,blind)['cases']
            bad=ask(root,5,BAD,dict(blind,anchors=[dict(i=c['i'],good=c.get('good')) for c in good]))['cases']
            pairs=pair(good,bad)
            before=diagnosis(code,pairs)
        except Exception as ex:
            problem='Probe unavailable: '+type(ex).__name__
    feedback=dict(pairs=pairs,before=before,error=problem)
    save(root/'challenge.json',feedback)
    retry=bool(problem or any(x['issues'] for x in before))
    final=code
    if retry:
        updated=ask(root,6,DRAFT+'\n'+REVISE,dict(msg,module=code,diagnostic=feedback),False)
        try:
            new,_=unpack(updated)
            if scenes and new!=scenes:feedback['schema_change']=True
            final=updated
        except Exception:feedback['invalid_edit']=True
    try:after=diagnosis(final,pairs) if retry and not feedback.get('schema_change') else ([] if retry else before)
    except Exception as ex:
        after=[];feedback['replay_error']=type(ex).__name__
    feedback.update(after=after,requested=retry,edited=final!=code)
    save(root/'audit.json',feedback)
    src={a:suite(s,'__' in k) for a,s in [('draft',code),('paired',final)]}
    for a,s in src.items():(root/(a+'_suite.py')).write_text(s)
    save(root/'delivery.json',src)
    return f"delivered pairs={len(pairs)} edit={final!=code}"
