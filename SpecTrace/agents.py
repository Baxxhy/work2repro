"""Three stateless roles linked by a typed, one-way evidence boundary."""
import ast
import json
from pathlib import Path
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from channel import STR, TOOLS, array, obj, save
import witness
import replay

class State(TypedDict,total=False):
    props:list
    api:dict
    factory:str
    projection:str
    code:str

def source(module):
    return Path(module.__file__).read_text()

def read_result(output):
    if "SPEC_RESULT=" not in output:raise ValueError(output[-1600:])
    return json.loads(output.rsplit("SPEC_RESULT=",1)[1].splitlines()[0])

def requirement(ask,public):
    schema=obj(properties=array(obj(quote=STR,claim=STR,rule=dict(type="string",enum=list(witness.RULES)),
                                    width=dict(type="integer"),slots=STR,competitor=STR)))
    plan=ask("requirement","""Extract 1 to 6 independent behavioral properties from the specification. Do not generate tests or assume an implementation. Quote each clause verbatim (continuous substring). For each property name a plausible wrong behavior, then choose the most specific relation whose input distinguishes it. Explain how to read its operands active,x,y from inputs only. Width is the number of equality keys, otherwise 0. Split independent typed boundaries. Only choose unconditional for a no-input stimulus. Prefer real input distinctions over generic guards. Multiple valid inputs do not imply multiple valid outputs.""",dict(public,rules=witness.RULES),schema)
    props=[]
    for i,p in enumerate(plan["properties"][:6]):
        if p["rule"]=="equality":p["width"]=max(1,min(12,p["width"]))
        p.update(id="P"+str(i),grounded=bool(p["quote"] and p["quote"] in public["spec"]))
        props.append(p)
    if not props:raise ValueError("No properties")
    return {"props":props}

API_CHECK="""
try:
    _params=[(k,str(v.kind),v.default is not inspect.Parameter.empty) for k,v in inspect.signature(target).parameters.items()]
except (ValueError,TypeError):
    _params=[]
_api=dict(module=getattr(target,'__module__',''),name=getattr(target,'__qualname__',''),parameters=_params)
print('SPEC_RESULT='+json.dumps(dict(api=_api,**measure(_props,target,build_cases,_facts))))
"""

def scenario(s,public,props,guide):
    history=[]
    best=None
    missing=witness.goals(props)
    start=0
    if hasattr(s,"checkpoint"):
        start=8
        history,best=s.checkpoint
        if best:
            missing=best[3]
            if best[0]==(0,0):return best[1]
    limit=start+3 if start else 8
    for step in range(start,limit):
        d=s.ask("scenario",TOOLS+"""
Construct INPUTS ONLY for the given properties. First locate the actual callable in repository sources using probe. Then submit factory and projection for automatic execution, no probe in that turn. factory is complete Python imports, global target bound directly, and build_cases() generator yielding fresh cases. No assertions, oracle, expected results or target invocation there. Cover diverse paths and multiple boundary values. projection is separate Python code def _facts(case) returning {property_id:(active,x,y)} read from actual pre-call args/kwargs, including defaults, never hardcode facts per case or derive from results. Follow supplied relation definitions exactly. False active for inapplicable cases. Return one triple per property when possible. For independent repeated triggers add more cases. Do not edit production. For branch ALWAYS supply (True, actual_boolean, None) for both input values, even if a slots description was wrong. For override ALWAYS read actual supplied value and actual fallback (not a flag). Verify import statements by executing them. Use feedback to close missing goals or repair setup; don't discard a valid error case. The final turn must submit both modules.""",
            dict(public,properties=props,rules=witness.RULES,missing=missing,guide=guide,history=history,turns_left=limit-step),
            obj(probe=STR,factory=STR,projection=STR))
        if not d["factory"]:
            history.append(dict(request=d["probe"],output=s.run(d["probe"])[:6500]))
            continue
        try:
            factory,projection=d["factory"],d["projection"]
            if any(isinstance(x,ast.Assert) for x in ast.walk(ast.parse(factory))):
                raise ValueError("Remove assertions in factory")
            tree=ast.parse(projection)
            if not any(isinstance(x,ast.Name) and x.id=="case" for x in ast.walk(tree)):
                raise ValueError("Projection must read case")
            result=read_result(s.run("\n".join((factory,projection,source(witness),"_props="+repr(props),API_CHECK))))
            save(s.dest/("witness%d.json"%step),result)
            if result["edits"]:
                expanded=witness.expand(factory,result["edits"])
                check=read_result(s.run("\n".join((expanded,projection,source(witness),"_props="+repr(props),API_CHECK))))
                save(s.dest/("expanded%d.json"%step),check)
                if set(check["missing"])<set(result["missing"]) and not any("error" in row for row in check["rows"]):
                    result,factory=check,expanded
            rows=result["rows"]
            errors=sum("error" in row for row in rows)
            if not rows or errors==len(rows):raise ValueError(str(rows[:2]) or "No cases")
            rank=(len(result["missing"]),errors)
            if best is None or rank<best[0]:
                best=(rank,dict(factory=factory,projection=projection,api=result["api"]),step)
                missing=result["missing"]
            if rank==(0,0):break
            feedback=dict(missing=result["missing"],rows=rows[:12])
        except Exception as e:
            feedback=str(e)[-1700:]
        history.append(dict(draft=d,feedback=feedback))
        history=history[-4:]
    if not best:raise RuntimeError("No callable factory")
    save(s.dest/"chosen.json",dict(step=best[2],missing=missing,expanded="_st_original" in best[1]["factory"]))
    return best[1]

CAPTURE="""
from contextlib import contextmanager as _cm
@_cm
def _capture(case):
    with _setup(case) as extra:
        ctx = dict(extra or {})
        ctx.update(args=tuple(case["args"]), kwargs=dict(case["kwargs"]))
        try:
            value = target(*case["args"], **case["kwargs"])
        except (Exception,SystemExit) as exc:
            error, value = exc, None
        else:
            error = None
        obs = _observe(ctx, value, error)
        yield ctx, obs

def check_case(case):
    with _capture(case) as (ctx,obs):
        _judge(ctx,obs)
"""

def validate_judge(code):
    tree=ast.parse(code)
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef) or tree.body[0].name!="_judge":
        raise ValueError("Return only def _judge(ctx,obs)")
    if not any(isinstance(n,ast.Assert) for n in ast.walk(tree)):raise ValueError("Missing assert")

def feedback(records):
    signals=set()
    for row in records:
        if "error" in row:signals.add(("runtime",row["error"]))
        for edit in row.get("edits",[]):
            if edit["outcomes"][0] in ("weak","strong"):
                signals.add((edit["pid"],edit["outcomes"][0],edit["field"]))
    return sorted(signals)

def improves(records):
    gains=0
    for row in records:
        if "error" in row:return False
        a,b=row["before"]
        if b.startswith("error"):return False
        if row["base"] and all(row["base"].values()) and a=="pass" and b!="pass":return False
        if False in row["base"].values() and a=="reject" and b!="reject":return False
        for e in row["edits"]:
            a,b=e["outcomes"]
            if a in ("kill","accept") and a!=b:return False
            if a in ("weak","strong"):
                if b=="unknown":return False
                gains+=int((a,b) in (("weak","kill"),("strong","accept")))
    return gains>0

def make_laws(s,contract,support):
    """Constrain the model to per-property expressions. The host never evaluates them."""
    ids=[p["id"] for p in contract["properties"]]
    relation=obj(field=STR,guard=STR,test=STR,expected=STR)
    rules=s.ask("oracle-law","""Independently formalize each property as four strings. The caller compiles these into def _laws(ctx,obs). 'field' is a bare key of ONE meaningful scalar from _observe (prefer actual value, text or count over a status field). 'guard' is a Python input applicability expression, e.g. True. Use False only if unsupported. 'test' is a Python Boolean expression checking the property with obs['fieldname'] and ctx; must change when that field violates the spec. 'expected' is a Python expression giving the required value derived from input, or None for a non-unique expectation. Use repr-style quotes in Python expressions for string constants. Only ctx, obs, builtins, and imports from support are available. Even if _setup yields {}, ctx ALWAYS includes ctx['args'] tuple and ctx['kwargs'] dict. Use public argument order to retrieve positional arguments. No target calls, introspection, or execution. Example for absolute value: field=value, guard=True, test=obs['value']==abs(ctx['args'][0]), expected=abs(ctx['args'][0]).""",
                dict(contract,support=support),obj(**{k:relation for k in ids}))
    lines=["def _laws(ctx,obs):","    verdicts={}"]
    for k in ids:
        rule=rules[k]
        # Preserve the quotes chosen for older Python versions in testbed images.
        guard,test,expected=(rule[name].strip() for name in ("guard","test","expected"))
        for expr in (guard,test,expected):
            ast.parse(expr,mode="eval")
        lines.append(f"    if ({guard}):")
        lines.append(f"        verdicts[{k!r}]=(({test}),{rule['field']!r},({expected}))")
    return "\n".join(lines+["    return verdicts"])

def oracle(s,public,state):
    # No access to factory, inputs, raw results or traces in any oracle payload.
    contract=dict(public,properties=state["props"],api=state["api"])
    permits={p["id"]:replay.alternatives(public["spec"],p) for p in state["props"]}
    draft_prompt="""Write a general Python oracle solely from spec, public API and case contract; no knowledge of concrete cases. No implementation introspection or calling target, no copied implementation. The provided framework runs:
with _setup(case) as ctx: call target(*case['args'],**case['kwargs']) once; set error to exception instance (including SystemExit) or None; value to return value or None; obs=_observe(ctx,value,error); _judge(ctx,obs).
Return support with any imports, @contextmanager def _setup(case) yielding a dict of extra pre-call state, patches or output capture. The framework ALWAYS supplies ctx['args'] (positional tuple) and ctx['kwargs'] (keyword dict) in _observe, _judge and _laws. Use these and the supplied parameter order to derive expectations, and def _observe(ctx,value,error) returning a FLAT dict of meaningful scalar observations (string, number, bool, None); project relevant fields, exception type/message and side effects, never pass/fail flags. No assertions in support. target is already bound globally. Do not rely on any other factory globals. Public parameters are [name,kind,has_default]. Return judge as ONLY def _judge(ctx,obs) with real Python asserts on observed fields, including specified exceptions. Work for unseen valid inputs. Avoid extra requirements and accidental dependencies. Assert the precise input-dependent property, not just a type or absence of errors. Design observations so a one-field change would violate the property. No markdown."""
    signals=[]
    for attempt in range(3):
        d=s.ask("oracle",draft_prompt,dict(contract,diagnostics=signals),obj(support=STR,judge=STR))
        try:
            support=d["support"]
            judge=d["judge"]
            validate_judge(judge)
            compile(support,"support","exec")
            if any(isinstance(n,ast.Assert) for n in ast.walk(ast.parse(support))):raise ValueError()
            laws=make_laws(s,contract,support)
            compile(laws,"laws","exec")
        except (ValueError,SyntaxError) as ex:
            signals=[type(ex).__name__]
            continue
        def test(extra=None):
            parts=[state["factory"],support,judge,CAPTURE,source(replay),laws]
            judges="[_judge]"
            if extra:
                parts.extend(["_previous=_judge",extra])
                judges="[_previous,_judge]"
            parts.append("print('SPEC_RESULT='+json.dumps(collect(build_cases,_capture,"+judges+",_laws,"+repr(permits)+"),default=str))")
            return read_result(s.run("\n".join(parts)))
        try:
            records=test()
        except ValueError:
            signals=["execution unavailable; ensure imports and setup work"]
            continue
        save(s.dest/f"audit{attempt}.json",records)
        signals=feedback(records)
        errors=[r for r in records if "error" in r or r["before"][0].startswith("error")]
        if not any(r.get("base") for r in records) and attempt<2:
            signals=["No property active. Preserve information needed to judge from ctx['args'], ctx['kwargs'] and observed scalar fields. Include meaningful pre-call state."]
            continue
        if errors and attempt<2:
            signals=[("execution",r.get("error") or r["before"][0]) for r in errors][:3]
            continue
        chosen=False
        if any(x[0]!="runtime" for x in signals):
            proposal=s.ask("oracle-revise","""Repair only the diagnosed assertion weakness (passes isolated property violation) or excess (rejects explicitly allowed alternative). Use spec to derive a correction. Return only def _judge(ctx,obs) with Python assertions. Preserve correct checks. No output values are provided.""",
                    dict(contract,support=support,judge=judge,diagnostics=signals),obj(judge=STR))["judge"]
            try:
                validate_judge(proposal)
                comparison=test(proposal)
                save(s.dest/"revision.json",comparison)
                if improves(comparison):
                    judge=proposal
                    chosen=True
            except (SyntaxError,ValueError):pass
        save(s.dest/"decision.json",dict(attempt=attempt,signals=signals,accepted=chosen,permissions=permits))
        return {"code":"\n\n".join((state["factory"],support,judge,CAPTURE))}
    raise RuntimeError("Oracle failed to execute")

def generate(s,project,text,case_contract,guide):
    public=dict(project=project,spec=text,case_contract=case_contract)
    graph=StateGraph(State)
    graph.add_node("Requirement",lambda state:requirement(getattr(s,"plan",s.ask),public))
    graph.add_node("Scenario",lambda state:scenario(s,public,state["props"],guide))
    graph.add_node("Oracle",lambda state:oracle(s,public,state))
    graph.add_edge(START,"Requirement")
    graph.add_edge("Requirement","Scenario")
    graph.add_edge("Scenario","Oracle")
    graph.add_edge("Oracle",END)
    return graph.compile().invoke({"props":[]})["code"]
