"""Three LangGraph agents. Only Scenario sees a repository, concrete inputs or outputs."""
import ast
import json
import re
from collections import Counter
from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from channel import STR, TOOLS, array, obj, save
import witness
import replay


class State(TypedDict, total=False):
    contract: str
    goals: dict
    judge: str
    scene: dict
    search: dict
    code: str


PLAN = """Reason backwards from the entire public requirement. Decompose into meaningful behaviors,
including interactions and boundaries. For each, identify a discriminating stimulus, the runtime evidence
that execution reached it (independent of correctness), and the necessary raw measurement. Do not write tests.
Work from the meaning of the requirement, not any particular testing framework."""

WRITE = """Design the measurement interface AND a spec oracle from the public requirement. Imagine a capable
experimenter who can arrange a real repository scenario and instrument any relevant behavior for you.
Ask for the semantic facts you need. Define a concise dictionary contract naming concrete fields and types:
x is pre-call input facts, y is raw observable effects of interest. These are your own projections,
not a generic call log. The experimenter will implement your interface. Only deep-copyable data;
do not put expected answers, verdicts or logic into the observations.
The proposed decomposition can be wrong. Rederive expected behavior from the original text and repair it
rather than dropping requirements. Use executable behavioral assertions, not checks on the logging format.
Return a single def _judge(x, y): with real Python asserts on raw measurements, arbitrary pure Python
computations and local standard library imports as needed. No access to project code, files or target.
When revising keep the supplied measurement interface unchanged. Derive applicability from inputs. Assert only what the spec supports,
including edge cases. Do not turn a failure into a skipped check. Use Python 3.9 syntax. No fences."""

SCENE = """Explore the repository, verify the actual public entry point, and implement the input and
measurement side of the attached judge. Distinguish similar APIs by reading source and running examples.
Use probe for a Python exploration step. To test a submission, supply:
module: complete imports and helpers, global target bound directly to real callable, build_cases(), and
def _observe(case): snapshot x before invoking target(*case["args"], **case["kwargs"]) once and return
(x,y) per contract. Capture observable behavior yourself using suitable Python tools. y may include extra
trace evidence. Extract actual facts, never expected values, pass/fail flags, or assertions. No source
inspection in the certificate. Support unseen calls. Never define _judge or check_case.
witness: a standalone def _witness(x,y): returning a dict mapping each goal id to a tuple of three booleans
computed from evidence: distinguishing input present, behavior reached, measurement collected. Design your
own executable predicates. Exclude unrelated earlier failures. Do not test correctness in these predicates.
The harness runs the combined check_case and reports errors, gaps and observations. Use them to correct
entry points, stimuli, instrumentation or integration. Keep and extend distinguishing cases. A failed
assertion may expose a real violation. NEVER remove a failing input, bias a measurement or weaken a check
to please this implementation. Judge is immutable. Put reasoning in note. After reviewing an executed
submission you may finish with empty code to keep it. By your last turn provide a complete runnable version."""

ATTACK = """Independently derive semantic counterexamples from the ORIGINAL requirement. Treat the submitted
assertions as an adversarial target, never as a reference. Find a specific behavior they would let through
despite a violation, or a requirement-supported behavior they would reject. Look for omitted clauses, faulty
expectations and guard escapes. No repository or real outputs are available. Focus on the central behavior.
For each contrast supply a unique short string id, a verbatim supporting quote, and a precise argument
why each side has its label for the SAME input, with other obligations preserved. kind='violation' pairs
a compliant value with a violation. kind='freedom' pairs TWO permitted alternatives and requires positive
textual permission for the variation. Silence never grants permission. Do not assume real outputs are valid.
Write one Python 3.9 generator def _pairs(x,y): using only these dictionaries and local standard library imports. Even one defensible weakness is useful.
Yield (id, path, good, other). path is a list of keys/indices into y, e.g. ['items',0,'name']. Compute two
distinct scalar values independently of the judge, one equal to the current leaf. You may also insert/delete
one scalar list item. No whole object exchange. Only yield for relevant inputs when the rest of y permits
the claimed contrast. Prefer a meaningful alternative to merely changing syntax or type. Preserve unrelated behavior. No calls to the judge or project. No fences."""

CONSTRUCT = """Derive contrasting behaviors directly from the requirement, without seeing any test or implementation.
Construct an executable Python generator def _pairs(x, y): over the given measurements. Produce meaningful
pairs for common inputs even when y already satisfies the requirement. Do not wait to observe a bug!
Yield (id, path, good, other) where id is a short string naming a contrast, path is a list of keys or
indices into y, good is the required scalar at that path derived from x, and other is a plausible violation.
Match one side to the actual leaf. Always try to cover the central requirement. Use independently justified
local changes, not other calls' outputs. One scalar list insertion or deletion is also possible.
For each id supply a verbatim quote and an argument for the labels under the same input, keeping all
other obligations satisfied. Use kind violation for required vs violating. Where the spec expressly permits
alternative outputs ALSO use kind freedom for two justified values. Silence is not permission. Use Python 3.9
and local standard library imports only. No fences."""

CHECK = """
def check_case(case):
    x, y = _observe(case)
    _judge(x, y)
"""


def source(m):
    return Path(m.__file__).read_text()


def function(code, name):
    node, = ast.parse(code.strip()).body
    if not isinstance(node, ast.FunctionDef) or node.name != name or node.decorator_list:
        raise ValueError("return just def "+name+"(x,y)")
    if [a.arg for a in node.args.args] != ["x","y"]:
        raise ValueError("parameters must be x,y")
    return [(n.lineno,n.col_offset) for n in ast.walk(node) if isinstance(n, ast.Assert)]


def counted(judge,name):
    """Record reaches at statement boundaries, even for inline conditional asserts."""
    lines=judge.strip().encode().splitlines(keepends=True)
    for line,col in sorted(function(judge,"_judge"),reverse=True):
        row=lines[line-1]
        lines[line-1]=row[:col]+b"_hits.append(1); "+row[col:]
    return re.sub(r"^def\s+_judge\b","def "+name,b"".join(lines).decode(),count=1)


def requirement(s, public):
    plan = s.ask("requirement", PLAN, public, obj(goals=array(
        obj(behavior=STR, stimulus=STR, activation=STR, measurement=STR))))
    state = dict(goals={"G"+str(i):p for i,p in enumerate(plan["goals"])})
    save(s.dest/"plan.json",state)
    return state


def assertion(s, data, role="oracle"):
    for attempt in range(3):
        schema=obj(reason=STR,judge=STR,**({"contract":STR} if role=="oracle" else {}))
        d = s.ask(role, WRITE, data, schema)
        try:
            if not function(d["judge"], "_judge"):
                raise ValueError("write executable assertions")
            d["judge"]=d["judge"].strip()
            return d
        except (SyntaxError,ValueError) as err:
            data = dict(data, syntax=str(err))
    raise ValueError("no assertion")


def certificate(scene, judge):
    return "\n\n".join((scene["module"], judge, CHECK))


def run(s, scene, judge, search=None, revision=None):
    if getattr(s,"inspect_checks",False) and not search:
        search=dict(generator="def _pairs(x,y): return ()")
    pieces = [certificate(scene,judge), scene["witness"], source(witness)]
    if search:
        pieces.extend([search["generator"], source(replay), counted(judge,"_draft")])
        if revision:
            pieces.append(counted(revision,"_candidate"))
    pieces.extend(["_search="+str(bool(search)), "_revising="+str(bool(revision)),
                   "_directions="+repr((search or {}).get("directions",{})),
                   "print('SPEC_RESULT='+json.dumps(_exercise(),default=str))"])
    text = s.run("\n\n".join(pieces))
    if "SPEC_RESULT=" not in text:
        raise ValueError(text[-1400:] or "no execution record")
    return json.loads(text.rsplit("SPEC_RESULT=",1)[1].splitlines()[0])


def gaps(goals, rows):
    missing = {}
    for k in goals:
        pool = [r["witness"][k] for r in rows if k in r.get("witness",{})]
        for i,stage in enumerate(("input","activation","measurement")):
            pool = [v for v in pool if v[i]]
            if not pool:
                missing[k] = stage
                break
    return missing


def scenario(s, public, guide, state):
    final = "scene" in state
    fresh = getattr(s,"inspect_checks",False)
    budget,phase = (4,"debug") if final else (10,"scenario")
    history,best = [],None
    judge = state["judge"]
    def test(scene, step):
        nonlocal best
        tree = ast.parse(scene["module"])
        if any(isinstance(n,ast.Assert) or isinstance(n,ast.FunctionDef) and
               n.name in ("check_case","_judge","target") for n in ast.walk(tree)):
            raise ValueError("only supply the observation side")
        function(scene["witness"],"_witness")
        rows = run(s,scene,judge)
        missing = gaps(state["goals"],rows)
        errors = sum(r["status"]=="error" or "witness_error" in r for r in rows)
        detail = dict(rows=rows,missing=missing,errors=errors)
        save(s.dest/f"{phase}{step}.json",detail)
        if not rows:
            raise ValueError("no cases")
        # An assertion rejection is never a cost. Choice among equally usable scenes is the agent's.
        rank = (int(errors>0),errors,len(missing))
        if best is None or rank<=best[0]:
            best = (rank,scene,step,detail)
        def covered(r):
            return r["status"]=="pass" and "witness_error" not in r and r.get("audit",{}).get("actual")!=["skip"]
        ordered = sorted(rows,key=covered)
        return dict(missing=missing,errors=errors,count=len(rows),evidence=ordered[:7],
                    unexecuted=[r["i"] for r in rows if r.get("audit",{}).get("actual")==["skip"]])
    if final:
        first=state["scene"]
        history.append(dict(scene=first,execution=test(first,0)))
    for i in range(1,budget+1):
        data=dict(public,guide=guide,goals=state["goals"],contract=state["contract"],judge=judge,
                  history=history[-4:],turns_left=budget+1-i)
        focus = ("Review the completed test. Use the shown run to debug any integration issues. "
                 "If sound, return finish true and leave module, witness, probe empty." if final else
                 "Submit with finish true when ready; execution gaps will still be returned.")
        if fresh:
            focus += """
The supplied binding is an exploratory starting point. Verify it against the requirement.
For discriminating input contrasts, _witness can refer to peers, a list of other cases' actual
pre-call x snapshots. Use it to verify the matched control exists where appropriate. Never use peers
inside the judge. Do not count invalid stimuli or an unrelated API as witnesses. 'unexecuted'
lists successful calls with no assertion reached. Never let probe-specific information enter
the public case arguments. Keep the original meaning of x and y even on exceptions."""
            if final:
                focus += """
Diagnose each failure as stimulus, observation, mistaken assertion, or real violation.
Only repair stimulus and measurement defects. Do not excuse the implementation. The supplied
module and witness are editable in your response, not repository files. Complete a demonstrated
repair now. Replace the entire module and witness together, or keep both if justified."""
            if best:
                data["editable"]=best[1]
        d=s.ask(phase,TOOLS+SCENE+focus, data, obj(note=STR,probe=STR,module=STR,witness=STR,finish={"type":"boolean"}))
        if d["module"]:
            scene=dict(module=d["module"],witness=d["witness"])
            try:
                feedback=test(scene,i)
            except (ValueError,SyntaxError) as ex:
                feedback=str(ex)[-1400:]
            history.append(dict(scene=scene,execution=feedback))
            if (isinstance(feedback,dict) and not feedback["errors"] and not feedback["missing"]
                    and d["finish"] and not (fresh and feedback["unexecuted"] and i<budget)):
                break
        elif d["probe"]:
            text=s.run(d["probe"])
            history.append(dict(probe=d["probe"],output=text[:5000]+text[5000:][-1600:]))
        elif best and d["finish"]:
            break
        else:
            history.append(dict(feedback="Submit complete module and witness"))
    if best is None:
        raise ValueError("no scenario could be executed")
    _,scene,step,_ = best
    save(s.dest/(phase+"-chosen.json"),dict(step=step,scene=scene))
    if final:
        code=certificate(scene,judge)
        audit=run(s,scene,judge,state.get("search"))
        save(s.dest/"final-audit.json",audit)
        return dict(code=code,scene=scene)
    return dict(scene=scene)


def evaluate(rows, directions, index=0):
    """Feedback contains contrast identifiers and verdicts only, no inputs or outputs."""
    scores,issues = {},Counter()
    for row in rows:
        audit=row.get("audit",{})
        if "problem" in audit:
            issues[audit["problem"]]+=1
        for j,pair in enumerate(audit.get("pairs",[])):
            k=pair["id"]
            a,b=pair["results"][index]
            expected=["pass","reject" if directions[k]=="violation" else "pass"]
            for side,actual in enumerate([a,b]):
                if actual==expected[side]:
                    tag="ok"
                elif actual.startswith("error"):
                    tag="error"
                elif actual=="skip":
                    tag="unexecuted"
                else:
                    tag="weak" if actual=="pass" else "strong"
                scores[row["i"],j,k,side]=tag
    summary=Counter((k,side,tag) for (_,_,k,side),tag in scores.items())
    return scores,dict(outcomes=[[k,side,tag,n] for (k,side,tag),n in summary.items()],issues=dict(issues))


def oracle(s, public, state, attempts=range(3)):
    if "judge" not in state:
        draft=assertion(s,dict(public,goals=state["goals"]))
        save(s.dest/"draft.json",draft)
        return dict(judge=draft["judge"],contract=draft["contract"])
    blind=dict(public,contract=state["contract"])
    draft,scene=state["judge"],state["scene"]
    data=dict(blind,judge=draft)
    best=None
    schema=obj(generator=STR, contrasts=array(obj(
        id=STR,quote=STR,argument=STR,kind=dict(type="string",enum=["violation","freedom"]))))
    for attempt in attempts:
        if attempt==2:
            if best and best[1]:
                break
            search=s.ask("oracle-contrast",CONSTRUCT,blind,schema)
        else:
            search=s.ask("oracle-search",ATTACK,data,schema)
        try:
            function(search["generator"],"_pairs")
            normalize=lambda t:" ".join(t.split()).rstrip(".")
            directions={p["id"]:p["kind"] for p in search["contrasts"]
                        if normalize(p["quote"]) and normalize(p["quote"]) in normalize(public["spec"])}
            search["directions"]=directions
            rows=run(s,scene,draft,search)
            save(s.dest/f"search{attempt}.json",dict(search=search,rows=rows))
            scores,feedback=evaluate(rows,directions)
            if best is None or len(scores)>len(best[1]) or any(t!="ok" for t in scores.values()):
                best=search,scores,feedback,attempt
            if any(t!="ok" for t in scores.values()):
                break
            data=dict(blind,judge=draft,previous=search,feedback=feedback,
                      retry="Try a different semantic blind spot. Return a complete generator. Use actual dictionary keys.")
        except (SyntaxError,ValueError) as e:
            data=dict(blind,judge=draft,retry="Generator did not run. Return just def _pairs(x,y): yielding contrasts.")
    decision=dict(selected=False)
    result=dict(judge=draft,search={})
    if best:
        search,scores,feedback,attempt=best
        result["search"]=search
        decision.update(attempt=attempt,feedback=feedback)
        if any(t!="ok" for t in scores.values()):
            revise=dict(blind,judge=draft,contrasts=search,feedback=feedback,
                        request="Rows are [contrast id,side (0 good,1 other),finding,count]. Re-derive from the raw spec. "
                        "Repair confirmed errors. Keep all justified checks. Decline unsound attacks by retaining the judge.")
            try:
                candidate=assertion(s,revise,"oracle-revise")["judge"]
                rows=run(s,scene,draft,search,candidate)
                save(s.dest/"revision.json",dict(candidate=candidate,rows=rows))
                old,_=evaluate(rows,search["directions"])
                new,_=evaluate(rows,search["directions"],1)
                bad=lambda d:{k for k,t in d.items() if t!="ok"}
                regression=any(not a.startswith("error") and b.startswith("error")
                               for r in rows for a,b in [r.get("audit",{}).get("actual",["",""])])
                if not regression and old==scores and bad(new)<bad(old):
                    result["judge"]=candidate
                    decision["selected"]=True
            except (SyntaxError,ValueError):
                decision["invalid_revision"]=True
    save(s.dest/"decision.json",decision)
    return result


def generate(s,project,text,case_contract,guide):
    public=dict(project=project,spec=text)
    graph=StateGraph(State)
    graph.add_node("Requirement",lambda state:requirement(s,public))
    graph.add_node("Oracle",lambda state:oracle(s,public,state))
    graph.add_node("Scenario",lambda state:scenario(s,dict(public,case_contract=case_contract),guide,state))
    graph.add_edge(START,"Requirement")
    graph.add_edge("Requirement","Oracle")
    graph.add_edge("Oracle","Scenario")
    graph.add_conditional_edges("Scenario",lambda state:END if "code" in state else "Oracle")
    return graph.compile().invoke({"goals":{}})["code"]
