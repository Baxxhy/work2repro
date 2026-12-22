"""Fresh generation, with public API discovery before oracle design and one joint review."""
import ast
import json
from langgraph.graph import StateGraph, START, END
from agents import (State, PLAN, CHECK, assertion, scenario, evaluate, run, certificate, function,
                    CONSTRUCT, ATTACK, gaps)
from channel import STR, TOOLS, obj, array, save
from refine import failures, finish_scene, REVIEW


SIGNATURE = """
import inspect, json
try:
    parameters = [(k, str(p.kind), p.default is not inspect.Parameter.empty)
                  for k,p in inspect.signature(target).parameters.items()]
except (TypeError,ValueError):
    parameters = []
print('PUBLIC_API='+json.dumps(dict(module=getattr(target,'__module__',None),
    name=getattr(target,'__qualname__',None),parameters=parameters)))
"""


class Fresh(State,total=False):
    api: dict
    binding: str
    rows: list
    before: list


def plan(s,public):
    d=s.ask("requirement",PLAN+"""
Quote the supporting clause. For each, give a plausible competing behavior and the smallest
input difference that separates them. Include nearby controls when they disambiguate the claim.
Distinguish input validity from required behavior. Do not assign meaning to unspecified choices.""",
            public,obj(goals=array(obj(quote=STR,behavior=STR,competitor=STR,
                                        stimulus=STR,activation=STR,measurement=STR))))
    result=dict(goals={f"G{i}":g for i,g in enumerate(d["goals"])})
    save(s.dest/"plan.json",result)
    return result


def locate(s,public,goals):
    history=[]
    for turn in range(5):
        if turn==4:
            d=s.ask("scenario-bind","""Finish the public binding using the exploration results.
Return executable imports and target = ... only in binding. Fix any failed import from the
actual package layout. Do not repeat an import known to fail. Do not implement a wrapper.""",
                    dict(public,goals=goals,history=history),obj(note=STR,binding=STR))
        else:
            d=explore(s,public,goals,history,turn)
        text=""
        if d["binding"]:
            text=s.run(d["binding"]+"\n"+SIGNATURE)
            if "PUBLIC_API=" in text:
                try:
                    api=json.loads(text.rsplit("PUBLIC_API=",1)[1].splitlines()[0])
                    result=dict(binding=d["binding"],api=api)
                    save(s.dest/"entry.json",result)
                    return result
                except (IndexError,ValueError):
                    pass
        item=dict(request=d,binding_result=text[-1500:])
        if d.get("probe"):
            output=s.run(d["probe"])
            item["probe_result"]=output[:3600]+output[3600:][-900:]
        history.append(item)
    return dict(binding="",api={})


def explore(s,public,goals,history,turn):
    return s.ask("scenario-locate",TOOLS+"""
Identify the correct public operation before any oracle is written. Locate the wording and its
owner in the current checkout. Compare similar entry points by their signature, documented
purpose and an actual call where useful. No repository history. Use probe to explore. When
ready, return just imports and target = ... in binding, no wrapper or test. Explain why this
entry reaches the requested behavior. On the last turn submit your best binding.""",
                dict(public,goals=goals,history=history,turns_left=4-turn),
                obj(note=STR,probe=STR,binding=STR))


def diagnostics(rows,scene,judge):
    problems=failures(rows,scene,judge)
    for p in problems:
        p["statement"]=[judge.splitlines()[i-1].strip() for i in p["judge_lines"]
                        if 0<i<=len(judge.splitlines())]
    return problems


def repair_runtime(s,code,spec,case_contract):
    """Repair only a broken measurement boundary. Keep the executed oracle byte for byte."""
    load=lambda name: json.loads((s.dest/name).read_text())
    rows=load("final-audit.json")
    if not any(r["status"]=="error" for r in rows):
        return code
    scene=load("debug-chosen.json")["scene"]
    judge=code[len(scene["module"])+2:-len(CHECK)-2]
    if certificate(scene,judge)!=code:
        raise ValueError("cannot isolate the frozen judge")
    s.inspect_checks=True
    attempted=(s.dest/"before-repair.json").exists()
    save(s.dest/"before-repair.json",rows)
    context=dict(spec=spec,case_contract=case_contract,goals=load("plan.json")["goals"])
    state=dict(scene=scene,judge=judge,rows=rows,contract=load("draft.json")["contract"])
    task={"note":"Trace each executed subscript back to its producer. Match the exact names, "
          "nesting and types needed by the immutable judge, using real input facts and raw "
          "observations. Preserve the original factory and all stimuli unless setup itself "
          "crashes. Do not fill missing measurements with fabricated defaults or suppress errors."}
    result={} if attempted else finish_scene(s,context,state,{"history":[task]})
    if not result:
        result=repair_observer(s,context,state)
    if not result:
        return code
    repaired=certificate(result["scene"],judge)
    save(s.dest/"final-audit.json",result["rows"])
    save(s.dest/"repair.json",dict(scene=result["scene"],missing=gaps(context["goals"],result["rows"])))
    return repaired


def repair_observer(s,context,state):
    """Iterate on one function. Partial fixes don't replace the factory or the judge."""
    scene=state["scene"]
    judge=state["judge"]
    def observer(module):
        return next((node for node in ast.parse(module).body
                     if isinstance(node,ast.FunctionDef) and node.name=="_observe"),None)
    node=observer(scene["module"])
    if node is None:
        return {}
    lines=scene["module"].splitlines(keepends=True)
    prefix="".join(lines[:node.lineno-1])
    suffix="".join(lines[node.end_lineno:])
    body="".join(lines[node.lineno-1:node.end_lineno])
    accesses=sorted({ast.unparse(n) for n in ast.walk(ast.parse(judge)) if isinstance(n,ast.Subscript)})
    def errors(rows):
        return [r for r in rows if r["status"]=="error" or "witness_error" in r][:3]
    evidence=dict(context,contract=state["contract"],accesses=accesses,
                  failures=errors(state["rows"]),fixed_code=prefix+suffix)
    # A prior full-module attempt may have fixed the first exception and exposed another.
    previous=sorted(s.dest.glob("finish?.json"))
    if previous:
        last=json.loads(previous[-1].read_text())
        m=last["scene"]["module"]
        prior=observer(m)
        if prior:
            evidence.update(previous_attempt=ast.get_source_segment(m,prior),next_errors=errors(last["rows"]))
    for step in range(3):
        prompt="""Repair the data interface in _observe(case) only. Work from the exact consumers
below. Follow every read including nested and conditional branches. Preserve fixes that already
worked. Use real inputs and measurements. Adapt representation losslessly for the operations
performed by the judge. No invented facts, default fillers or verdicts. Do not change stimuli,
call semantics or assertions. Never catch assertion failures. Call target exactly once on the
original case. Return just the complete function with any needed local imports. Leave it empty
if no honest measurement fix exists.

FROZEN CONSUMER
""" + judge + "\nEDITABLE FUNCTION\n" + body
        d=s.ask("scenario-observe",prompt,evidence,obj(note=STR,observe=STR))
        if not d["observe"]:
            break
        proposal=d["observe"].strip()
        try:
            fn,=ast.parse(proposal).body
            if not isinstance(fn,ast.FunctionDef) or fn.name!="_observe" or fn.decorator_list or any(
                    isinstance(n,ast.Assert) for n in ast.walk(fn)):
                raise ValueError("Only return def _observe(case)")
            trial=dict(scene,module=prefix+proposal+"\n"+suffix)
            rows=run(s,trial,judge)
            save(s.dest/f"observe{step}.json",dict(scene=trial,rows=rows))
            body=proposal
            evidence=dict(context,contract=state["contract"],fixed_code=prefix+suffix,
                          accesses=accesses,failures=errors(rows))
            if rows and not errors(rows):
                return dict(scene=trial,rows=rows)
        except (SyntaxError,ValueError) as exc:
            evidence["error"]=str(exc)[-700:]
    return {}


def challenge(s,public,state):
    # First construct independently of the draft. A subsequent attack may target the code.
    data=dict(public,contract=state["contract"])
    result=[]
    for i,prompt in enumerate((CONSTRUCT,ATTACK)):
        if i:
            data.update(judge=state["judge"])
        search=s.ask("oracle-search" if i else "oracle-contrast",prompt,data,
            obj(generator=STR,contrasts=array(obj(id=STR,quote=STR,kind=STR,argument=STR))))
        norm=lambda x:" ".join(x.split()).rstrip(".")
        directions={p["id"]:p["kind"] for p in search["contrasts"]
                    if p["kind"] in ("violation","freedom") and norm(p["quote"])
                    and norm(p["quote"]) in norm(public["spec"])}
        search["directions"]=directions
        try:
            function(search["generator"],"_pairs")
            rows=run(s,state["scene"],state["judge"],search)
        except (ValueError,SyntaxError):
            continue
        passed=[r for r in rows if r["status"]=="pass"]
        outcomes,feedback=evaluate(passed,directions)
        save(s.dest/f"search{i}.json",dict(search=search,rows=passed,feedback=feedback))
        if outcomes:
            result.append(dict(search=search,feedback=feedback))
            if any(tag!="ok" for tag in outcomes.values()):
                break
    return result


def review(s,public,state):
    scene,judge,rows=state["scene"],state["judge"],state["rows"]
    current=diagnostics(rows,scene,judge)
    searches=challenge(s,public,state) if any(r["status"]=="pass" for r in rows) else []
    skips=[r["i"] for r in rows if r.get("audit",{}).get("actual")==["skip"]]
    data=dict(public,contract=state["contract"],judge=judge,current=current,
              before_debug=state["before"],unexecuted=skips,contrasts=searches)
    if not (current or skips or any(t!="ok" for a in searches for _,_,t,_ in a["feedback"]["outcomes"])):
        return {}
    for i in range(2):
        d=s.ask("oracle-review",REVIEW+"""
Resolve both sources of evidence together. The exact failing statement is supplied. Separate
invalid input from a requirement violation. Reconstruct each disputed claim from its quote
before accepting either a failure diagnosis or a contrast label. A replay demonstrates the
assertion's response only. Reject attacks whose labels assume an unspecified representation.
Do not reintroduce an unsupported expectation to satisfy a synthetic contrast.""",
                data,obj(reason=STR,judge=STR))
        candidate=d["judge"].strip()
        if not candidate or candidate==judge:
            return {}
        try:
            if not function(candidate,"_judge"):
                raise ValueError("no assertions")
            trial=run(s,scene,candidate)
        except (SyntaxError,ValueError):
            data["retry"]="Candidate cannot execute. Supply a standalone Python assertion function."
            continue
        save(s.dest/f"candidate{i}.json",dict(judge=candidate,rows=trial))
        if not any(r["status"]=="pass" for r in rows) and any(r["status"]=="pass" for r in trial):
            searches=challenge(s,public,dict(state,judge=candidate,rows=trial))
            data["post_repair_contrasts"]=searches
        feedback=[]
        for j,attack in enumerate(searches):
            search=attack["search"]
            try:
                pairs=run(s,scene,judge,search,candidate)
                save(s.dest/f"paired{i}-{j}.json",pairs)
                passed=[r for r in pairs if r["status"]=="pass" or r.get("audit",{}).get("actual",[])[-1:]==["pass"]]
                feedback.append(evaluate(passed,search["directions"],1)[1])
            except (SyntaxError,ValueError):
                feedback.append(dict(unavailable=True))
        result=dict(proposal=d,failures=diagnostics(trial,scene,candidate),replays=feedback,
                    unexecuted=[r["i"] for r in trial if r.get("audit",{}).get("actual")==["skip"]])
        if not trial or any(r["status"]=="error" for r in trial):
            data["retry"]=result
            continue
        choice=s.ask("oracle-confirm","""Choose between two executed assertion functions from the original
requirement. Verify that a change is needed and actually fixes the stated defect without excusing
a violation. Reconsider each changed or newly skipped check, including failures that disappeared.
Synthetic labels are fallible. Do not prefer fewer rejections. Decline a change that depends on
an unsupported assumption. No real outputs or implementation are available.""",
                     dict(data,candidate=result),obj(reason=STR,adopt={"type":"boolean"}))
        if choice["adopt"]:
            return dict(judge=candidate,rows=trial)
        break
    return {}


def generate(s,project,text,case_contract,guide):
    s.inspect_checks=True
    public=dict(project=project,spec=text)
    context=dict(public,case_contract=case_contract)

    def experiment(st):
        if "api" not in st:
            return locate(s,context,st["goals"])
        inputs=dict(context,binding=st["binding"],api=st["api"])
        built=scenario(s,inputs,guide,st)
        scene=built["scene"]
        chosen=json.loads((s.dest/"scenario-chosen.json").read_text())
        before=json.loads((s.dest/f"scenario{chosen['step']}.json").read_text())["rows"]
        debug=scenario(s,inputs,guide,dict(st,scene=scene))
        scene=debug["scene"]
        rows=json.loads((s.dest/"final-audit.json").read_text())
        save(s.dest/"observed.json",rows)
        return dict(scene=scene,rows=rows,before=diagnostics(before,built["scene"],st["judge"]))

    def oracle(st):
        known=dict(public,public_api=st["api"])
        if "judge" not in st:
            draft=assertion(s,dict(known,goals=st["goals"],
                instruction="Use the public signature for call compatibility only. Derive behavior from the requirement."))
            save(s.dest/"draft.json",draft)
            return dict(judge=draft["judge"],contract=draft["contract"])
        revision=review(s,known,st)
        judge=revision.get("judge",st["judge"])
        rows=revision.get("rows",st["rows"])
        save(s.dest/"decision.json",dict(selected=bool(revision),missing=gaps(st["goals"],rows)))
        save(s.dest/"final-audit.json",rows)
        return dict(code=certificate(st["scene"],judge))

    graph=StateGraph(Fresh)
    graph.add_node("Requirement",lambda st:plan(s,public))
    graph.add_node("Scenario",experiment)
    graph.add_node("Oracle",oracle)
    graph.add_edge(START,"Requirement")
    graph.add_edge("Requirement","Scenario")
    graph.add_edge("Scenario","Oracle")
    graph.add_conditional_edges("Oracle",lambda st:END if "code" in st else "Scenario")
    return graph.compile().invoke({"goals":{}})["code"]
