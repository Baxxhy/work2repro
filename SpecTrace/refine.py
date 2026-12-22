"""Resume only the matching V3 generation artifacts. No evaluation inputs."""
import ast
import hashlib
import json
import re
import shutil
from langgraph.graph import StateGraph, START, END
from agents import ATTACK, SCENE, State, certificate, function, gaps, run, evaluate
from channel import STR, TOOLS, array, obj, save


DIAGNOSE = """
This is maintenance of an existing certificate. Inspect each real failure first. Trace it from
the public requirement through the scenario and the observation. Distinguish malformed stimulus,
measurement error, wrong expectation and actual nonconformance. Explain the evidence per failing
index and uncertainty in note. Check setup and the public API with probes where needed. Never
infer the intended behavior from what the target happens to do. Fix only demonstrable scenario
defects. Preserve failing distinctions and coverage, including on unseen calls. No filtering,
swallowing violations or changing the problem. A correctly observed violation MUST keep failing.
If the oracle is suspect explain which clause needs review. You cannot edit it. Use minimal edits
to the existing module and/or witness. Each before is an exact unique substring, including whitespace.
Return edits=[] with probe to explore, or both empty to finish. Any edits are executed for your
review, even on the last turn. Work only with the current checkout, no history or network."""

REVIEW = """Review a frozen assertion against the ORIGINAL requirement. First diagnose EACH real
failure at its actual judge line (1-based). You have pre-call facts, witness triples (stimulus,
activation, collection) and failure locations, never implementation source or actual outputs.
Some failures may already have been addressed by scenario repairs. Separate invalid setup or
measurement from a faulty interpretation and a genuine implementation violation. Independently
derive the supported expectation for this input. Cite the exact clause and explain the implications.
Preserve detection of real violations. Never rationalize a change because it would make a test pass.
Also examine any replayed synthetic contrasts on passing cases, [id,side,finding,count], side 0 is
compliant. Check the semantic labels independently. Fix real loopholes, decline invalid attacks.
Only change _judge for a specific justified defect. Retain other valid checks. No case exceptions,
skipping checks or assertions on incidental facts. Do not use implementation knowledge. If uncertain
leave it unchanged. Give diagnosis and rationale in reason. Return judge='' to keep, else a complete
def _judge(x,y): with Python 3.9 asserts using the same contract and only local stdlib imports.
Audit the failing expression for unsupported assumptions about representation, exact formatting,
identity and applicability. Distinguish what the requirement necessarily implies from one possible
encoding. When overconstrained, positively check the full specified semantics instead."""


def restore(s, base):
    hashes = {}
    def read(name):
        raw = (base/name).read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw) if name.endswith(".json") else raw.decode()

    goals = read("plan.json")["goals"]
    draft = read("draft.json")
    scene = read("debug-chosen.json")["scene"]
    d = read("decision.json")
    judge = read("revision.json")["candidate"] if d["selected"] else draft["judge"]
    if certificate(scene, judge) != read("final.py"):
        raise ValueError("V3 trace does not reconstruct exact final")
    search = read(f"search{d['attempt']}.json")["search"] if "attempt" in d else {}
    previous = read("final-audit.json")
    save(s.dest/"origin.json", hashes)
    rows = run(s, scene, judge)
    save(s.dest/"initial.json", rows)
    return dict(goals=goals, contract=draft["contract"], scene=scene, judge=judge,
                search=search, rows=rows, previous=previous)


def failures(rows, scene, judge):
    """Only diagnostics at the judge boundary. Neither exception messages nor y cross."""
    offset = scene["module"].count("\n") + 2
    evidence = []
    for r in rows:
        if r["status"] == "pass":
            continue
        lines = re.findall(r'File "<string>", line (\d+), in _judge\b', r.get("detail",""))
        positions = [r["judge_line"]] if "judge_line" in r else [
            int(n)-offset for n in lines if 0 < int(n)-offset <= len(judge.splitlines())]
        evidence.append(dict(i=r["i"], status=r["status"], x=r.get("x"), witness=r.get("witness"),
                             judge_lines=positions))
    return evidence


def repair_scene(s, public, state, phase):
    scene, rows = state["scene"], state["rows"]
    history = []
    def evidence(items):
        return [{k:v for k,v in r.items() if k!="audit"} for r in items if r["status"]!="pass"]
    previous = evidence(state["previous"]) if phase=="diagnose" else []
    if not previous and not evidence(rows):
        return {}
    for turn in range(4):
        data = dict(public, goals=state["goals"], contract=state["contract"], judge=state["judge"],
                    scene=scene, prior_failures=previous, failures=evidence(rows),
                    passing_examples=[{k:r.get(k) for k in ("i","x","y")} for r in rows if r["status"]=="pass"][:2],
                    missing=gaps(state["goals"],rows), history=history, turns_left=4-turn)
        d = s.ask("scenario-"+phase, TOOLS+SCENE.split("To test a submission")[0]+DIAGNOSE,
                  data, obj(note=STR,probe=STR,edits=array(obj(field=STR,before=STR,after=STR))))
        item = dict(note=d["note"])
        history.append(item)
        if d["edits"]:
            try:
                trial = scene.copy()
                for edit in d["edits"]:
                    k, old = edit["field"], edit["before"]
                    if k not in scene or not old or trial[k].count(old)!=1:
                        raise ValueError("Use unique exact before text in module or witness")
                    trial[k] = trial[k].replace(old,edit["after"],1)
                if any(isinstance(n,ast.Assert) or isinstance(n,ast.FunctionDef) and
                       n.name in ("check_case","_judge","target") for n in ast.walk(ast.parse(trial["module"]))):
                    raise ValueError("Only change setup and observation")
                function(trial["witness"],"_witness")
                result = run(s,trial,state["judge"])
                save(s.dest/f"{phase}{turn}.json",dict(scene=trial,rows=result))
                if not result or any(r["status"]=="error" or "witness_error" in r for r in result):
                    item["invalid_trial"] = dict(edits=d["edits"],errors=[r for r in result if
                        r["status"]=="error" or "witness_error" in r][:3])
                    continue
                scene, rows = trial, result
                item["applied"] = True
            except (ValueError,SyntaxError) as exc:
                item["error"] = str(exc)[-1200:]
        elif d["probe"]:
            item.update(probe=d["probe"],output=s.run(d["probe"])[:6000])
        else:
            break
    save(s.dest/("scenario-"+phase+".json"),dict(history=history,rows=rows,scene=scene))
    return dict(scene=scene,rows=rows)


def challenge(s, public, state, cached=None):
    """Fresh blind attack. Only passing cases contribute to the feedback."""
    data = dict(public, contract=state["contract"], judge=state["judge"])
    search = cached or s.ask("oracle-search", ATTACK+"\nFocus on violations that evade the existing assertions on passing cases.",
                   data, obj(generator=STR, contrasts=array(obj(id=STR,quote=STR,argument=STR,kind=STR))))
    norm = lambda t:" ".join(t.split()).rstrip(".")
    search["directions"] = {p["id"]:p["kind"] for p in search["contrasts"] if p["kind"] in ("violation","freedom")
                            and norm(p["quote"]) and norm(p["quote"]) in norm(public["spec"])}
    try:
        function(search["generator"],"_pairs")
        rows = run(s,state["scene"],state["judge"],search)
    except (SyntaxError,ValueError):
        return {}
    passed = [r for r in rows if r["status"]=="pass"]
    findings, feedback = evaluate(passed,search["directions"])
    save(s.dest/"attack.json",dict(search=search,rows=passed,feedback=feedback))
    return dict(search=search,feedback=feedback if any(tag!="ok" for tag in findings.values()) else {})


def review(s, public, state, attack=None):
    phase = "semantic" if attack else "real"
    info = dict(public, contract=state["contract"], judge=state["judge"],
                original=state["initial_failures"], current=failures(state["rows"],state["scene"],state["judge"]))
    if attack is not None:
        info.update(attack)
        info["instruction"] = "Real failures already reviewed. Preserve justified rejections. Address only confirmed synthetic issues."
    if not (info["original"] or info["current"] or info.get("feedback")):
        return {}
    for attempt in range(2):
        d = s.ask("oracle-"+phase, REVIEW, info, obj(reason=STR,judge=STR))
        candidate = d["judge"].strip()
        if not candidate or candidate==state["judge"]:
            return {}
        try:
            if not function(candidate,"_judge"):
                raise ValueError("No assertions")
            rows = run(s,state["scene"],candidate)
            save(s.dest/f"{phase}-candidate{attempt}.json",dict(judge=candidate,rows=rows))
            if not rows or any(r["status"]=="error" and r["i"] not in
                    {o["i"] for o in state["rows"] if o["status"]=="error"} for r in rows):
                info["retry"] = dict(candidate=candidate,execution=failures(rows,state["scene"],candidate))
                continue
            for name,search in [("old",state["search"]),("new",info.get("search"))]:
                if search:
                    paired = run(s,state["scene"],state["judge"],search,candidate)
                    save(s.dest/f"{phase}-replay-{name}.json",paired)
            return dict(judge=candidate,rows=rows)
        except (SyntaxError,ValueError):
            info["retry"] = "Candidate or paired replay could not execute. Return valid standalone function."
    return {}


class ResumeState(State,total=False):
    rows: list
    previous: list
    initial_failures: list
    reviewed: bool


def finish_scene(s, public, state, diagnosis):
    """Turn the investigation into editable code, without another tool round."""
    scene = state["scene"]
    evidence = dict(public, contract=state["contract"], judge=state["judge"],
                    failures=[r for r in state["rows"] if r["status"]!="pass"],
                    investigation=[item["note"] for item in diagnosis["history"]])
    for i in range(2):
        prompt = """Apply the evidence from your earlier investigation to the certificate printed below.
This text IS the editable certificate. It is not a file in the repository. Make the concrete repair
now where the evidence shows a faulty stimulus, wrong entry point, or unreliable measurement.
Preserve the cases, intended distinctions, and support unseen calls. Keep target bound directly to
the actual public callable. No assertions, expected values, or modifications of the target or judge.
Never neutralize a real failure. Leave both strings empty if no defensible scenario fix exists.
Return the complete corrected module as Python source and only supply a new witness if needed.
Describe what each failing case establishes and any remaining uncertainty.

EDITABLE MODULE
""" + scene["module"] + "\nEDITABLE WITNESS\n" + scene["witness"] + "\nREAD ONLY JUDGE\n" + state["judge"]
        d = s.ask("scenario-finish",prompt,evidence,obj(note=STR,module=STR,witness=STR))
        if not d["module"]:
            break
        trial = dict(module=d["module"],witness=d["witness"] or scene["witness"])
        try:
            function(trial["witness"],"_witness")
            if any(isinstance(n,ast.Assert) or isinstance(n,ast.FunctionDef) and
                   n.name in ("check_case","_judge","target") for n in ast.walk(ast.parse(trial["module"]))):
                raise ValueError("Only supply setup and observation")
            rows = run(s,trial,state["judge"])
            save(s.dest/f"finish{i}.json",dict(scene=trial,rows=rows))
            if rows and not any(r["status"]=="error" or "witness_error" in r for r in rows):
                return dict(scene=trial,rows=rows)
            evidence["retry"] = dict(trial=trial,errors=[r for r in rows if r["status"]=="error" or "witness_error" in r][:3])
        except (ValueError,SyntaxError) as exc:
            evidence["retry"] = dict(trial=trial,error=str(exc)[-1000:])
    return {}


def resume(s, base, project, text, case_contract, guide, cache=None):
    public = dict(project=project,spec=text)
    context = dict(public,case_contract=case_contract,guide=guide)
    if cache:
        # This checkpoint is for investigations that left the exact V3 certificate intact.
        if (cache/"final.py").read_bytes() != (base/"final.py").read_bytes():
            raise ValueError("edited certificate, not a diagnosis-only checkpoint")
        for folder in cache.glob("[0-9]*-*"):
            shutil.copytree(folder,s.dest/folder.name)
        s.calls = len(list(s.dest.glob("[0-9]*-*")))
        s.cost = json.loads((cache/"cost.json").read_text())
        save(s.dest/"cost.json",s.cost)
        save(s.dest/"checkpoint.json",dict(calls=s.calls))
    original = restore(s,base)
    def requirement(state):
        scene,judge = original["scene"],original["judge"]
        current = failures(original["rows"],scene,judge)
        prior = failures(original["previous"],scene,judge)
        return dict(original,initial_failures=current if current==prior else prior+current)

    def scenario(state):
        if not state.get("reviewed"):
            if cache:
                if state["initial_failures"]:
                    investigation=json.loads((cache/"scenario-diagnose.json").read_text())
                    return finish_scene(s,dict(public,case_contract=case_contract),state,investigation)
                return {}
            return repair_scene(s,context,state,"diagnose")
        if any(r["status"]=="error" for r in state["rows"]) and state["judge"]!=original["judge"]:
            return repair_scene(s,context,state,"integration")
        return {}

    def oracle(state):
        if cache and not state["initial_failures"]:
            if (cache/"attack.json").exists():
                shutil.copyfile(cache/"attack.json",s.dest/"attack.json")
            return dict(reviewed=True)
        updates = review(s,public,state)
        current = dict(state,**updates)
        if any(r["status"]=="pass" for r in current["rows"]):
            cached = None
            if cache and (cache/"attack.json").exists() and not updates:
                cached=json.loads((cache/"attack.json").read_text())["search"]
            attack = challenge(s,public,current,cached)
            if attack.get("feedback"):
                updates.update(review(s,public,current,attack))
        return dict(updates,reviewed=True)

    graph = StateGraph(ResumeState)
    graph.add_node("Requirement",requirement)
    graph.add_node("Scenario",scenario)
    graph.add_node("Oracle",oracle)
    graph.add_edge(START,"Requirement")
    graph.add_edge("Requirement","Scenario")
    graph.add_conditional_edges("Scenario",lambda st:END if st.get("reviewed") else "Oracle")
    graph.add_edge("Oracle","Scenario")
    end = graph.compile().invoke({"goals":{}})
    rows = run(s,end["scene"],end["judge"])
    save(s.dest/"final-audit.json",rows)
    save(s.dest/"decision.json",dict(scene_changed=end["scene"]!=original["scene"],
        judge_changed=end["judge"]!=original["judge"],missing=gaps(end["goals"],rows)))
    return certificate(end["scene"],end["judge"])
