"""Three LangGraph nodes. Only the scenario node receives a repository tool."""
import ast
import json
import re
from pathlib import Path
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from channel import STR, TOOLS, array, obj, save
import witness
import replay


class State(TypedDict, total=False):
    props: list
    module: str
    code: str


def enum(*values):
    return dict(type="string", enum=list(values))


PROPERTY = obj(
    quote=STR, claim=STR, inputs=STR, pre=STR, focus=STR, stimulus=STR,
    channel=enum("return", "outcome", "warnings", "stream", "signature", "protocol", "derived"),
    method=STR, count=dict(type="integer"), field=STR, observation=STR,
    op=enum("equal", "contains", "excludes", "one_of", "range", "unordered", "matches"),
    expect=STR, rival=STR)
PLAN = """Infer 1-6 testable behavioral properties solely from the public specification.
First inventory conditional clauses, defaults, protocol fallback, public type alternatives and boundary cases. Prioritize the most specific conditions, including the last sentence. For each use an EXACT continuous quote. Model one atomic relation on one observation.
Define in 'inputs' a small FLAT dictionary x of named primitive pre-call facts to extract from actual arguments/resources. Use consistent keys across properties. No outputs or expected values in x.
'pre' is a Python expression over x for applicability on any valid case. 'focus' is a separate Python expression over x selecting particularly discriminating stimuli (e.g. user value differs from fallback, duplicates actually present, or exactly one key differs). True only where no stronger witness needed. Explain what to construct in stimulus. Make separate properties for independent branches including exceptional boundaries and defaults. Include a rival: Python expression over x producing a plausible wrong behavior (such as returning a fallback, misrouting a field, dropping a protocol step, a forbidden token). Use None if none known. A rival must be an actual competing value of the SAME observation type; focus is only credited if this rival fails the law.
'channel' specifies activation evidence. return for a scalar return (field value); outcome for exception behavior (field error = class name or None, message = text or None; split class and message). warnings for warnings or validation side effects including absence (field warning_count or warnings). stream captures printed text. signature for public typed metadata. protocol when behavior depends on dispatch of a named instance method on arguments, with method and minimum count (else method='' count=0). derived for fields or observable state. For signature/derived/protocol name a scalar field to extract (protocol may use value). Describe required measurement in observation. Do not turn a raw observation into a pass/fail flag.
'op' relates that scalar y to 'expect', a Python expression computed ONLY from x, literals, builtins and re. equal means exact, contains/excludes check e in y, one_of a finite set, range a closed interval [low,high], matches full regex, unordered multiset equality. For string constants include Python quotes. Avoid overclaiming unspecified outputs, distinguish absence of a side effect from a return value. For explicitly permitted output alternatives include the entire licensing clause. Separate an explicit value and an omitted/default value. Parameter documentation is not a return value. Use derived to project observable downstream behavior. For public parameter type contracts use signature and field ann_NAME (NAME is the parameter name) which gives normalized text of the annotation, if present; check documented alternatives with contains. For skipped validation measure relevant warnings as well as exceptions, including a stress input that would cause validation when enabled. Protocol fallbacks need a property targeting the precise triggering sequence, not only generic returns. For transformation of a set of tokens use a generic input-indexed relation for all tokens, not just one fixed example. No markdown, test cases or code from any repository."""


def expression(text, names):
    """No evaluation on the host. Restrict expressions to their declared input vocabulary."""
    code = text.strip()
    tree = ast.parse(code, mode="eval")
    local = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    available = set(names.split()) | local | set(
        "re any all bool str int float isinstance type tuple list set dict len max min abs sum "
        "sorted round range enumerate zip repr chr ord reversed map filter frozenset".split())
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id not in available:
            raise ValueError("unknown variable "+n.id)
        if isinstance(n, (ast.NamedExpr, ast.Lambda)) or isinstance(n, ast.Attribute) and (
                n.attr.startswith("__") or n.attr in {"pop","append","extend","clear","remove","update",
                                                      "discard","insert","add","sort","reverse","setdefault"}):
            raise ValueError("invalid expression")
    return code


def grounded(text, quote):
    collapse = lambda s: " ".join(s.split())
    return bool(collapse(quote)) and collapse(quote) in collapse(text)


def obligations(spec):
    """Clause-level coverage constraints. They request review, never supply an oracle."""
    for method in sorted(set(re.findall(r"__[a-zA-Z]\w*__", spec))):
        if "NotImplemented" in spec and re.search(r"(?i)both|either|fallback", spec):
            yield ("Exercise the fallback in "+method+" with two actual dispatches and declined results. "
                   "Quote the full condition.", lambda p, m=method:
                   p["channel"]=="protocol" and p["method"]==m and p["count"]>=2
                   and "NotImplemented" in p["quote"])
    if re.search(r"(?i)defaults? to|default value is", spec):
        yield ("Cover an omitted argument and derive the default from its source.",
               lambda p:"default" in p["quote"].lower())
        yield ("Cover an explicit override with a value different from the default.",
               lambda p: bool(re.search(r"explicit|override|provided|supplied", p["claim"], re.I)))
    if re.search(r"(?i)no [^.]*validation|skip[^.]*validation", spec):
        yield ("Check the absence of validation-related warnings using the warnings channel.",
               lambda p:p["channel"]=="warnings")
    for param in re.findall(r"\b(\w+)\s*:\s*(?:str|float|int|bool)\s*(?:or|[|])\s*None\s*,", spec):
        yield ("Represent the documented nullable type via signature field ann_"+param+
               " when an annotation exists, independent of successful argument binding.",
               lambda p, f="ann_"+param:p["channel"]=="signature" and p["field"]==f)


def requirement(ask, public):
    notes = []
    best = []
    best_score = None
    conditions = list(obligations(public["spec"]))
    for i in range(3):
        proposed = ask("requirement", PLAN, dict(public, errors=notes), obj(properties=array(PROPERTY)))
        props, notes = [], []
        for p in proposed["properties"][:6]:
            try:
                p = dict(p)
                q = p["quote"].strip()
                if not grounded(public["spec"], q) and q.endswith(".") and grounded(public["spec"], q[:-1]):
                    p["quote"] = q[:-1]
                if not grounded(public["spec"], p["quote"]):
                    raise ValueError("quote does not occur in specification")
                for key in ("pre", "focus", "expect", "rival"):
                    p[key] = expression(p[key], "x")
                if not p["field"].isidentifier():
                    raise ValueError("use a simple field name")
                spec = " ".join(public["spec"].split())
                q = " ".join(p["quote"].split())
                before, _, after = spec.partition(q)
                full = (not before.strip() or before.rstrip()[-1] in ".!?") and (
                    not after.strip() or q[-1] in ".!?" or after.strip() in (".", "!"))
                p.update(id="P"+str(len(props)), grounded=True, licensed=full)
                p["declines"] = (p["channel"]=="protocol" and "NotImplemented" in q and
                                 bool(re.search(r"(?i)both", q)) and p["count"]>=2)
                props.append(p)
            except (ValueError, SyntaxError) as e:
                notes.append(str(e)[:140])
        uncovered = [note for note, satisfies in conditions if not any(map(satisfies, props))]
        notes.extend(uncovered)
        score = (len(conditions)-len(uncovered), len(props))
        if props and (best_score is None or score > best_score):
            best_score = score
            best = props
        if props and not notes:
            break
    if not best:
        raise ValueError("No grounded property")
    return {"props":best}


def source(m):
    return Path(m.__file__).read_text()


def definitions(props, audit=False):
    pieces = ["_PROPS="+repr(props)]
    for name in ("pre", "focus", "expect", "rival"):
        if not audit and name in ("focus", "rival"):
            continue
        pieces.append("_"+name+"={"+",".join(
            repr(p["id"])+":lambda x: ("+p[name]+")" for p in props)+"}")
    return "\n".join(pieces)


def execute(s, module, props, checks=""):
    program = "\n\n".join((source(witness), module, definitions(props, True), checks,
                            source(replay), "print('SPEC_RESULT='+json.dumps(_collect("+str(bool(checks))+"),default=str))"))
    out = s.run(program)
    if "SPEC_RESULT=" not in out:
        raise ValueError(out[-1500:] or "no execution record")
    return json.loads(out.rsplit("SPEC_RESULT=", 1)[1].splitlines()[0])


SCENE = """Construct inputs and RAW observation adapters. First use probe to locate the right repository entry point. Check actual imports and APIs. Use the repository's clues and exact public terminology to disambiguate similar functions. Inspect alternate entrypoints. Do not change production. Avoid editing or reading anything outside the repository or installed public packages.
Submit in module (probe empty) all imports, global target bound DIRECTLY to actual callable, build_cases() yielding fresh cases (ideally 4-15), def _inputs(case) returning the pre-call x dict per contract and def _extra(case,value,error) returning a dict of any extra observed scalar fields. Always use the exact keys required by the contract. No asserts, expectations, copied implementation, or oracle. Never invoke target yourself in module. The caller invokes once per case after input snapshot. No top-level probes. Use only standard Python supported in testbed.
Input facts must be extracted from actual parameters or resource state. Use deepcopy-safe scalar/list/dict values. No fabricated facts or case IDs. Preserve absent/default/explicit distinctions. If a branch requires reaching a specific Python helper inside target, set module constant _milestones = {'P0':'helper_name', ...}. Use only a real entry event independent of correctness, never require an effect whose absence could be correct. Python calls get counted at runtime. Activation is independent of whether the result is right. Trigger protocol and special branches with real objects. Cover positive, negative, edge, and contrasting cases. Include unambiguous stimuli on which a plausible shortcut fails.
Every non-None rival must disagree with expect on focused examples. The framework automatically captures value (if returned), error (class name or None), message, warnings (list of texts), warning_count, stream (stdout+stderr), annotations (dict), ann_NAME (annotation text if present, e.g. ann_color for parameter color), and monitors requested method dispatch. Do NOT use a computed property to smuggle a verdict into input facts. Prefer extracting an observable scalar from an object over checking the entire object. For inputs causing a protocol fallback, supply real objects or subclasses that deliberately decline the protocol, independent of the target result. For API documentation, use the callable whose signature matches all parameters. Do not redefine these fields. _extra can read actual returned object state, metadata via inspect.signature(target), or exercise a returned object. It runs even on error; handle this explicitly. Optional @contextlib.contextmanager def _arrange(case) yielding once for scoped patches and cleanup. Never read source/bytecode inside a certificate. On feedback fix missing activation, measurements or invalid setup, preserving already useful cases. Actual bad behavior is allowed. Last turn MUST submit a complete module."""


def gaps(props, rows):
    missing = {}
    for p in props:
        pid = p["id"]
        pool = [r.get("props", {}).get(pid, {}) for r in rows]
        for step in ("pre", "focus", "activated", "observed"):
            pool = [r for r in pool if r.get(step)]
            if not pool:
                missing[pid] = step
                break
    return missing


def scenario(s, public, props, guide):
    history, missing, best = [], {}, None
    for i in range(9):
        d = s.ask("scenario", TOOLS+SCENE, dict(public, properties=props, guide=guide,
                  history=history[-4:], missing=missing, turns_left=9-i), obj(probe=STR, module=STR))
        module = d["module"]
        if not module:
            output = s.run(d["probe"])
            history.append(dict(probe=d["probe"], output=output[:4500]+output[4500:][-1500:]))
            continue
        try:
            tree = ast.parse(module)
            if any(isinstance(n, ast.Assert) for n in ast.walk(tree)):
                raise ValueError("remove all assertions")
            funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
            if not {"build_cases", "_inputs", "_extra"} <= funcs:
                raise ValueError("supply build_cases, _inputs, _extra")
            if any(name in funcs for name in ("check_case", "_capture", "_active", "_satisfies", "target")):
                raise ValueError("do not replace framework functions")
            protected = {"_pre","_expect","_checks","_active","_capture","_monitor","_satisfies","_PROPS","check_case"}
            if any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in protected
                   for n in ast.walk(tree)) or funcs & protected:
                raise ValueError("framework name collision")
            rows = execute(s, module, props)
            miss = gaps(props, rows)
            save(s.dest/("witness%d.json"%i), dict(rows=rows, missing=miss))
            errors = sum("error" in r or any("error" in z for z in r.get("props", {}).values()) for r in rows)
            if not rows or all("error" in r for r in rows):
                raise ValueError(str(rows[:2])[-1250:] or "empty factory")
            rank = (bool(errors), len(miss), errors,
                    sum(["observed","activated","focus","pre"].index(a) for a in miss.values()))
            if best is None or rank < best[0]:
                best = (rank, module, i, rows)
                missing = miss
            if not miss and not errors:
                break
            msg = dict(missing=miss, records=rows[:6])
        except (ValueError, SyntaxError) as exc:
            msg = str(exc)[-1400:]
        history.append(dict(module=module, feedback=msg))
    if best is None:
        raise RuntimeError("No executable scenario")
    save(s.dest/"chosen.json", dict(step=best[2], missing=missing))
    return {"module":best[1]}


ORACLE = """You are a blind reviewer and assertion writer. For each property assess whether the public requirement actually entails its relation for all cases satisfying pre. Mark supported=false for invented constraints, arbitrary internal representations, or claims inconsistent with the specification. Explain your assessment in reason and copy the exact evidence quote from the property. Treat signature metadata as evidence of a documented type if present, not a demand for annotations. A derived field is a measurement, not necessarily a returned attribute. Write only the condition expression (omit the assert keyword) in test over x (input facts), y (the single measured field, NOT the entire record), e (already evaluated expect). Use the measured y directly. guard is a Python expression for when to check, normally True because pre is already enforced. Use Python builtins and re only. Do not assume every result is correct. No code blocks."""


def assertions(ask, public, props):
    # The structured-output endpoint disallows quotes and newlines in enum literals.
    # For those spans reference the immutable quote by its property id.
    refs = {p["id"]:p["id"] if any(c in p["quote"] for c in ('"', '\n','\r')) else p["quote"] for p in props}
    note = " For restricted enum strings use the provided property id as the quote reference." if any(
        refs[k]==k for k in refs) else ""
    data = ask("oracle", ORACLE+note, dict(public, properties=props),
               obj(**{p["id"]:obj(quote=enum(refs[p["id"]]), reason=STR, supported={"type":"boolean"},
                                    guard=STR, test=STR) for p in props}))
    for p in props:
        d = data[p["id"]]
        if d["quote"] == p["id"] == refs[p["id"]]:
            d["quote"] = p["quote"]
        if not d["supported"] or not grounded(d["quote"], p["quote"]) or not grounded(public["spec"], d["quote"]):
            d["excluded"] = "unsupported"
            continue
        try:
            d["guard"] = expression(d["guard"] or "True", "x y e")
            test = d["test"].strip()
            if re.match(r"^assert\b", test):
                stmt, = ast.parse(test).body
                if not isinstance(stmt, ast.Assert):
                    raise ValueError("expected one assertion")
                test = ast.get_source_segment(test, stmt.test)
            d["test"] = expression(test, "x y e")
            if not any(isinstance(n, ast.Name) and n.id == "y" for n in ast.walk(ast.parse(d["test"], mode="eval"))):
                raise ValueError("no measured field")
        except (ValueError, SyntaxError):
            d.update(guard="True", test="_satisfies("+repr(p["op"])+",y,e)", invalid=True)
    return data


def checks(props, draft, selection, audit):
    lines = []
    for p in props:
        k = p["id"]
        d = draft[k]
        test = "_satisfies("+repr(p["op"])+",y,e)"
        if audit or k in selection:
            lines.append(f"def _c{k}(x,y,e):\n    assert {test}\n    return True")
        if k not in selection:
            lines.append(f"def _a{k}(x,y,e):\n    if ({d['guard']}):\n        assert ({d['test']})\n        return True\n    return False")
    def mapping(name, selected):
        return name+"={"+",".join(repr(p["id"])+":"+("_c" if p["id"] in selected else "_a")+p["id"]
                                  for p in props)+"}"
    if audit:
        lines.append(mapping("_canonical", {p["id"] for p in props}))
    lines.append(mapping("_draft" if audit else "_checks", selection))
    return "\n".join(lines)


def failures(rows, k, candidate=False):
    """Index evidence by original stimulus and edit, not by aggregate pass counts."""
    out = {}
    for r in rows:
        a = r.get("props", {}).get(k, {})
        if "truth" not in a:
            continue
        status = a["canonical" if candidate else "before"]
        if status != ("pass" if a["truth"] else "reject"):
            out[(r["i"], "actual")] = ("unexecuted" if status=="skip" else
                                         "error" if status.startswith("error") else
                                         "rejects-required" if a["truth"] else "misses-violation")
        for edit in a.get("edits", []):
            tag = edit["after" if candidate else "tag"]
            if tag not in ("kill", "accept"):
                out[(r["i"], edit["direction"])] = tag
    return out


def evidence(rows):
    return [(r["i"], k, a.get("truth"), a.get("activated"), a.get("observed"),
             [(t["field"], t["old"], t["new"], t["direction"]) for t in a.get("edits", [])])
            for r in rows for k,a in r.get("props", {}).items()]


def oracle(s, public, state):
    props, module = state["props"], state["module"]
    draft = assertions(s.ask, public, props)
    save(s.dest/"draft.json", draft)
    accepted = [p for p in props if "excluded" not in draft[p["id"]]]
    if not accepted:
        raise ValueError("no requirement-backed checks")
    def run(selected):
        return execute(s, module, accepted, checks(accepted, draft, selected, True))
    rows = run(set())
    save(s.dest/"audit.json", rows)
    repairs = {}
    for p in accepted:
        k = p["id"]
        bad = failures(rows, k)
        if bad and failures(rows, k, True).keys() < bad.keys():
            repairs[k] = [[*key, why] for key, why in bad.items()]
    selected = set(repairs)
    if selected:
        second = run(selected)
        save(s.dest/"verified.json", second)
        if evidence(rows) != evidence(second) or any(
                not failures(second, k).keys() < failures(rows, k).keys() for k in selected):
            selected.clear()
    save(s.dest/"decision.json", dict(proposals=repairs, selected=sorted(selected)))
    return {"code":"\n\n".join((source(witness), module, definitions(accepted),
                                 checks(accepted, draft, selected, False)))}


def generate(s, project, text, case_contract, guide):
    public = dict(project=project, spec=text, case_contract=case_contract)
    def plan(state):
        result = requirement(s.ask, public)
        save(s.dest/"contract.json", result["props"])
        return result
    graph = StateGraph(State)
    graph.add_node("Requirement", plan)
    graph.add_node("Scenario", lambda state:scenario(s, public, state["props"], guide))
    graph.add_node("Oracle", lambda state:oracle(s, public, state))
    graph.add_edge(START, "Requirement")
    graph.add_edge("Requirement", "Scenario")
    graph.add_edge("Scenario", "Oracle")
    graph.add_edge("Oracle", END)
    return graph.compile().invoke({"props":[]})["code"]
