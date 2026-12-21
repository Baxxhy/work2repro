"""Public requirements only. No candidate value pool, no feedback from benchmark versions."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import json,sys,random
from model import ask,save

def read(p):return json.loads(Path(p).read_text())

DIRECT="""Plan three high value test scenarios for this requirement. Think like an expert tester.
Vary behaviors, interactions and boundaries that might expose a real bug. For each scenario describe
what input properties to arrange and what should be observable. No code yet. Be concise.
Return {"ideas":["...","...","..."]}."""
MUTATE="""Mutate the *meaning* of this requirement before picking any concrete input.
Describe three plausible distinct implementation mistakes, each by changing one documented behavior.
For each, describe a single observable yes/no question for which the original and mutated rule
can give opposite answers. Include relevant circumstances and dependencies of the input if any.
Use the specified public behavior even for indirect wrappers. No implementation, candidate test
values, fixtures or code. Return {"ideas":[{"original":"...","mutation":"...","question":"..."},
...]} with exactly three entries. Be concise."""
DIRECT2="""Turn each of the three ideas in order into a concrete input design brief for a Python
test author. Keep only useful conditions. Be creative about constructing realistic inputs and
scenarios that reveal incorrect behavior. Return {"briefs":["...","...","..."]}. No code."""
FORM="""For EACH of the three ideas, in the same order, formalize the two predictions on ONE
observable as functions of semantic input properties, BEFORE choosing any concrete input.
Use a local dictionary of named Boolean facts about constructible inputs, such as relationships,
omission, boundaries or shape. Do not enumerate concrete choices. Use simple identifiers.
Write formulas as Python expressions using these names and only True False and or not parentheses.
domain: realizability dependencies between facts, True if none.
guard: where both predictions are specified and the question is meaningful.
original and mutated: deterministic yes/no answers to the same question. Avoid implications with
free outputs. Include all decisive input conditions in the formulas. Then work out yourself a
small assignment of facts sufficient for the answers to differ. Omit irrelevant facts in your
assignment. Use JSON booleans. Return exactly {"rules":[{"facts":{"a":"meaning","b":"meaning"},
"domain":"True","guard":"a","original":"b","mutated":"False","assignment":{"a":true,"b":true}},
...]} with three rules. Use facts specific to the requirement, not the example."""
DRIVER="""Write one shared Python module making this documented behavior observable for arbitrary
real inputs. No tests or concrete cases now. Another author will supply inputs AFTER reading this.
Define target(*args, **kwargs) that calls the actual public entry, or a thin wrapper reaching it.
Allow the author to supply arbitrary real objects, receiver and arguments, omitted options or full
fixture state as needed. Document the interface briefly. Use the given paths and signatures.
Define observe(case) which calls target(*case['args'], **case['kwargs']) and reports a stable,
informative, JSON-friendly observation of the requested effect, including any documented exception,
not process identifiers, object addresses or temporary paths. Define accept(y, case) returning bool
checking that specific requirement from the observation and actual input. Derive expectations
independently, never by calling the target. Do not hardcode any particular input, restrict to
a choice menu or silently accept unknown failures. Allow inputs of different sizes and types.
Keep code compact. Only definitions/imports at module scope. No network, subprocess, introspection
of source, external tests, skip or patching the target. Output Python code only."""
MAKE="""Implement just the input constructors, using the provided common Python driver unchanged.
It is already in the module. Follow the three design briefs in order. Build *real concrete* inputs
for the public API that realize the requested semantic conditions and expose the difference.
You decide the values, objects and setup. You may use available library constants and documented
examples. Support three cases independently. Output raw Python defining:
def make(i): for i=0,1,2 return exactly {'args': tuple, 'kwargs': dict} to call target.
Do not call the target, observe or accept here. No extra keys.
def readback(i,case): independently inspect constructed arguments/objects BEFORE execution.
Return a dict mapping the corresponding brief's named input facts to their actual Boolean values,
including unspecified facts if observable. If none are named return {}. Use None for unknown.
Never copy the requested assignment or infer values from i alone. No hidden tags or test answers.
If a condition cannot be met, make your best realistic test input anyway.
You may import modules and define helpers. No redefinition of driver functions, no pytest tests,
source inspection, external commands, network, or replacement of the target. Keep it concise."""

def query(root,n,instruction,info,structured=True):
    root.mkdir(parents=True,exist_ok=True)
    answer=ask(root,n,instruction,info,False)
    if not structured:return answer
    try:return json.JSONDecoder(strict=False).raw_decode(answer.lstrip())[0]
    except ValueError:return {}

def prepare(k,t,tag):
    d=Path('.runs',k,tag)
    public={'requirement':t}
    if tag=='driver':
        out=query(d,3,DRIVER,public,False)
    else:
        direct=tag=='direct'
        ideas=query(d,1,DIRECT if direct else MUTATE,public)
        out=dict(ideas=ideas,design=query(d,2,DIRECT2 if direct else FORM,dict(public,ideas=ideas)))
    save(d/'result.json',out)

def batch(jobs,workers):
    random.Random(20261222005424).shuffle(jobs)
    with ThreadPoolExecutor(workers) as p:
        calls={p.submit(fn,*args):args for fn,*args in jobs}
        for f in as_completed(calls):
            a=calls[f]
            print(a[0],a[-1],str(f.exception())[:180] if f.exception() else 'done',flush=True)
    if any(f.exception() for f in calls):raise SystemExit(1)

if __name__=='__main__':
    db=read('.cache/input.json')
    batch([(prepare,k,t,tag) for k,t in db.items() for tag in ['direct','mutation','driver']],int(sys.argv[1]))
