"""A shared input space and executable harness. The two selectors differ only in their planning."""
import json,sys,random
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from model import ask,save

SPACE="""From this public API requirement, design a small family of *realizable* input constructions
for testing one central documented behavior. Choose the most directly relevant public entry or wrapper
that reaches it. Include concrete literal examples from the documentation when available and
meaningful boundary conditions, optional arguments, state etc. Keep it easy to instantiate offline.
Represent a concrete fixture as a vector of independent, zero-based integer choices x0,x1,... . Each
axis has a short list of concrete alternatives; aim for 2-4 axes with 2-5 values each. Allow one axis
if appropriate. Make the product legal and interesting, at least 3 distinct assignments if possible.
Include negative inputs only for documented rejection. Describe a common simple observable that can
be read at runtime and its expected behavior as a function of these choices, without using the target
to compute expectations. Do not select a test suite. Return exactly
{"call":"fixture and real API call","axes":[{"name":"...","options":["description of value at index zero","another concrete value"]}],"read":"what to read","expect":"how to tell if correct for each choice"}."""
DRIVER="""Write the shared executable test harness for the given input space. Output a complete
Python module as raw code. No tests or assertions yet. All imports must use real production modules.
Respect the entry's path and signature, never inspect the implementation. No external commands,
network, skip, or patching the target. Use small real fixtures. Use exactly these interfaces:
* def target(*args, **kwargs): call the real API, including constructing real objects if needed.
* def make(p): p is a tuple of ZERO BASED integer option INDICES in axes order. Return exactly
{'args': tuple_of_actual_positional_arguments, 'kwargs': dict_of_actual_keywords} for target.
Build actual input values, objects and state here rather than forwarding indices. Never call target
in make. No private fixture packages. No side data in the case dictionary.
* def readback(case): independently inspect the actual constructed args/kwargs or their properties
before the call, return a list of inferred indices in axis order. Use None for unverifiable indices.
Never read the original choices or store them secretly.
* def observe(case): actually call target(*case['args'], **case['kwargs']) and return a deterministic
primitive, tuple, list or dict exposing the relevant result (include effects or exception type
if required). Avoid memory addresses, temp filenames and randomness. Keep error and success distinct.
* def accept(y,p): return a Python bool judging that actual observation according to the requirement
and the concrete input p. Never consult the target for expected values. If names or dates are
variable, check the documented relation. No top-level execution apart from definitions and imports."""
DIRECT="""As a test engineer, use the requirements and input space to plan strong inputs. Analyze
the most useful ordinary and boundary scenarios, interactions and likely mistakes to catch. No formal
notation required. Return {"plan":"short coverage strategy with suggested combinations"}."""
MUTATE="""From the original text, propose up to three different small plausible misinterpretations
of the central behavior which could affect the specified observation. For each give a Boolean property
of that observation and two DETERMINISTIC predictions for the same property as functions of the
choice INDICES. Use a guard to restrict to inputs where both predictions are justified. Never use
a free output or a one-way implication. Respect omitted and explicit arguments. A property can be
membership, identity, exception, equality, state effect etc. Give valid Python boolean expressions
using ONLY integer indices x0, x1, ... in axis order, integer literals, == != < <= > >=,
and or not parentheses and True False. No names of options, calls, indexing or other syntax.
E.g. x0 == 1 and x1 != 0 means option 1 on first axis and any nonzero option on second.
Return {"mutants":[{"change":"single altered obligation","property":"one observable property",
"guard":"True","original":"x0 == 1","mutated":"False"}]}. Expressions must reflect your actual
scenarios; don't copy examples. Prefer errors that need combinations of features to expose."""
SELECT="""Choose the best THREE distinct inputs to detect subtle bugs in this real API using the
requirement, available choices and provided analysis. If there are competing behaviors, aim to
distinguish as many as possible on observable outputs, satisfying the guard and making predictions
differ. No tool calls. Each row is one vector of zero-based option indices, one per axis in order.
Return {"inputs":[[0,1],[1,0],[1,1]],"why":"brief"} using the actual dimensions and indices."""

def read(p):return json.loads(Path(p).read_text())

def stage(k,t,which):
    d=Path('.runs',k,which)
    d.mkdir(exist_ok=True,parents=True)
    ctx=dict(requirement=t)
    def call(n,p,raw=False):
        a=ask(d,n,p,ctx,False if raw else True)
        return a
    if which=='space':
        result=call(1,SPACE)
    else:
        ctx['space']=read(d.parent/'space/result.json')
        if which=='driver':
            result=call(2,DRIVER,True)
        else:
            ctx['analysis']=call(3,MUTATE if which=='mutation' else DIRECT)
            result=dict(plan=ctx['analysis'],selection=call(4,SELECT))
    save(d/'result.json',result)
    print('finished',k,which,flush=True)

def main(db,workers):
    ids=sorted(db)
    random.Random(20261222).shuffle(ids)
    with ThreadPoolExecutor(workers) as pool:
        def schedule(k,a):return pool.submit(stage,k,db[k],a)
        starts={schedule(k,'space'):k for k in ids}
        pending={}
        for f in as_completed(starts):
            k=starts[f]
            if f.exception():
                print('error',k,'space',repr(f.exception())[:240],flush=True)
                continue
            for a in ('driver','direct','mutation'):pending[schedule(k,a)]=(k,a)
        for f in as_completed(pending):
            if f.exception():print('error',*pending[f],repr(f.exception())[:240],flush=True)
if __name__=='__main__':
    main(read(sys.argv[1]),int(sys.argv[2]))
