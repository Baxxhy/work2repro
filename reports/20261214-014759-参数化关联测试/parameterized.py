"""Parameterize an atomic requirement before generating the official certificate."""
import ast
import json
from pathlib import Path

from isolated import ask
from relational_smt import solve

FORMAL = """Read the target, public declarations, documentation and related requirements as data.
Return one JSON object only, no tools. Encode ONE testable observable relation Phi for this target.
Inspect all clauses for ambiguity first. Prefer a genuine ambiguity affecting multiple feasible
inputs with a documented common policy over a simpler unambiguous clause. Consider defaults,
tie resolution, policy choices or ordering only where justified. For example a contract may require
choosing a single rounding mode, floor or ceiling, for all calls under a given configuration.
Use distinct inputs which can expose this choice; do not invent a policy if none is implied.
If no shared rule exists, still model any local ambiguity and preserve its freedom. Otherwise
model a deterministic relation. Use a short contiguous exact quote of the target as focus.
Use this shape (example only, do not copy the example's thresholds or policy):
{"obligations":["input condition -> required effect"], "focus":"exact nonempty target quote",
 "variables":[{"name":"x","type":"int","role":"in","meaning":"actual input or pre-state"},
 {"name":"y","type":"bool","role":"out","meaning":"observable predicate or post-state"}],
 "domain":["and",[">=","x",0],["<=","x",8]],
 "options":["threshold 3","threshold 5"],"phi":["=","y",[">=","x",["if",["=","theta",0],3,5]]],
 "shared":false,"scope_keys":[],"scope_source":"target","scope_quote":"","open":[]}
Variables have type int or bool. Use observable booleans for complex objects, changed fields,
exceptions or order. Encode enums with documented integer codes. Include the exact mapping to real
inputs and observations in meanings. Keep all other explicit obligations in obligations.
domain restricts only inputs; include feasible bounds, valid combinations and business invariants.
Phi includes every necessary trigger and result for the modeled property, including local freedom.
Represent genuine uncertainty as an unknown integer theta indexing options starting at zero (1 to 8
options). Each index represents one possible assignment to ALL ambiguous decisions in this relation.
Do not pick a preferred option. Use only one option when clear. For open-ended possibilities keep
unspecified dimensions unconstrained. Avoid false exhaustive lists. Keep each option total on domain.
Use prefix arrays with operators and/or (variadic), not (unary), = != < > <= >= + - implies xor
(binary), if (ternary), in (value followed by allowed integers). Variables are JSON strings, constants
integers and booleans. No Python, no free symbols, no floats. Use theta directly, never declare it.
Set shared true only where the text or related contract supports a single policy across multiple
observations. Include an exact source quote and source ID, and put all input variables defining
the business scope (configuration, group etc.) in scope_keys; the solver equates these across probes.
A global policy has no keys. If consistency is only per call, if inputs cannot be probed together, or
if alternatives are non-exhaustive, set shared false. Never make target tests assert another spec."""
REVIEW = """Return JSON {"approved":true/false,"reason":"..."}. No tools. Independently inspect
the target, context and formula. Approve only if the same unknown parameter must be shared by
the proposed probes, all legitimate choices are represented, scope keys are adequate, and the
inputs can be observed together through the public interface. Veto when unsure."""
GUIDE = """
Supplementary parameterized test plan. The original target requirement controls the test.
Do not fix theta. Preserve unrelated explicit obligations and do not assert unspecified details.
For the supplied probes add a top-level helper def _sg_observe(probes): to the certificate code.
It receives a list of input dictionaries and returns a list of output dictionaries in that order,
one per probe, with exactly the specified bool/int fields. It must exercise the actual target,
construct public inputs, observe actual results or exceptions, and keep the same scope across the
group. Never hardcode results. Return None if a probe cannot be bound faithfully. The harness
will add the derived assertions automatically. Keep normal build_cases, target and check_case
fully usable, including ordinary deterministic checks. Do not invoke the helper yourself.
"""


def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2))


def derive(data,request):
    plan=json.loads(request(FORMAL,data))
    if not plan.get('focus','').strip() or plan['focus'] not in data['target']:
        fix='Return JSON {"focus":"..."} only. Select a short exact continuous quote from target supporting the formula. Never paraphrase. If unsupported return empty focus. No tools.'
        plan['focus']=json.loads(request(fix,dict(target=data['target'],formula=plan)))['focus']
    if not plan['focus'].strip() or plan['focus'] not in data['target']:
        raise ValueError('untraceable target')
    quote=plan.get('scope_quote','')
    source=data.get(plan.get('scope_source',''),'')
    plan['shared']=bool(plan.get('shared') is True and len(plan['options'])>1 and
                        isinstance(source,str) and quote.strip() and quote in source)
    if not plan['shared']:
        plan['scope_keys']=[]
    result=solve(plan)
    if result.get('relation'):
        try:
            review=json.loads(request(REVIEW,dict(evidence=data,plan=plan,
                                                   probes=result['relation']['inputs'])))
            if not isinstance(review,dict):
                raise ValueError('invalid review')
        except Exception as exc:
            review=dict(approved=False,reason=type(exc).__name__)
        result['review']=review
        if review.get('approved') is not True:
            result['relation']=None
    result['plan']=plan
    return result


def augment(cli,model,prompt,spec,instance,files,dest):
    try:
        dest.mkdir(parents=True,exist_ok=True)
        related=json.loads((Path(__file__).parent/'related.json').read_text())
        data=dict(target=spec['text'],**related.get(instance+'_'+spec['spec_id'],{}))
        for f in files:
            for index,(signature,doc) in enumerate(f.get('interfaces',[])):
                key=str(len(data))+'_'+str(index)
                data['signature'+key]=signature
                if doc:
                    data['doc'+key]=doc[:4000]
        write(dest/'public_input.json',data)
        result=derive(data,lambda instruction,payload:ask(cli,model,instruction,payload))
        write(dest/'decision.json',result)
        if not result.get('certain') and not result.get('relation'):
            if result['status']=='solved':
                return prompt+'\nPreserve these obligations and leave open details unspecified:\n'+json.dumps(
                    {k:result['plan'].get(k,[]) for k in ('obligations','open')})
            return prompt
        # Never expose the deliberately inconsistent output tuple to the generator.
        payload={k:result['plan'].get(k) for k in ('obligations','open','variables','scope_keys','scope_quote')}
        for key in ('certain','relation'):
            if result.get(key):
                payload[key]=result[key]['inputs']
        return prompt+GUIDE+json.dumps(payload)
    except Exception as exc:
        try:
            write(dest/'decision.json',dict(status='fallback',reason=type(exc).__name__))
        except OSError:
            pass
        return prompt


def attach(code,result):
    tree=ast.parse(code)
    functions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    if not {'_sg_observe','check_case','build_cases'}<=functions.keys():
        return code
    if any(isinstance(n,ast.Name) and n.id.startswith('_param_') for n in ast.walk(tree)):
        return code
    probes=[result[k] for k in ('certain','relation') if result.get(k)]
    if not probes:
        return code
    types={v['name']:v['type'] for v in result['plan']['variables'] if v['role']=='out'}
    # Retain the original case schema and evaluate the additional probes only once.
    extra="""
_param_original = check_case
_param_done = False

def check_case(case):
    global _param_done
    _param_original(case)
    if _param_done:
        return
    _param_done = True
"""
    for probe in probes:
        extra+=f"""
    try:
        observations = _sg_observe({probe['inputs']!r})
        valid = (isinstance(observations, (list, tuple)) and len(observations) == {len(probe['inputs'])}
                 and all(isinstance(row, dict) and all(type(row[key]) is (bool if ty == 'bool' else int)
                         for key, ty in {types!r}.items()) for row in observations))
    except Exception:
        valid = False
    if valid:
        assert {probe['python']}, 'observations violate the parameterized requirement'
"""
    combined=code+'\n'+extra
    compile(combined,'<parameterized certificate>','exec')
    return combined


def bind(dest,code):
    try:
        result=json.loads((dest/'decision.json').read_text())
        candidate=attach(code,result)
        applied=candidate!=code
        write(dest/'binding.json',dict(attached=applied,certain=applied and bool(result.get('certain')),
                                      relation=applied and bool(result.get('relation'))))
        return candidate
    except Exception:
        return code
