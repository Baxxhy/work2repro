"""Scoped concrete obligations for observed calls. Never send results or assertions to the proposer."""

import ast, json, re, subprocess
from .models import WitnessCase, EpistemicState
from .roles import blind_packet


def packet(spec, code, sg, inputs):
    calls = list(inputs)
    if sg:
        from .roles import calls as literals

        for item in literals(code):
            pair = [item["target_symbol"], item["input_binding"]]
            if pair[0] == "target" and pair not in calls:
                calls.append(pair)
    schemas = {}
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.ClassDef) and any(
            ast.unparse(d).endswith("dataclass") for d in node.decorator_list
        ):
            schemas[node.name] = [
                ast.unparse(s) for s in node.body if isinstance(s, ast.AnnAssign)
            ]
    return dict(
        requirement=spec.requirement + "\n" + spec.public_docs,
        entries=spec.entry_points,
        calls=[
            [i, n, re.sub(r"TypeRef\('[^']*?<locals>\.", "TypeRef('", b)]
            for i, (n, b) in enumerate(calls)
        ],
        schemas=schemas,
    ), calls


def propose(backend, data):
    msg = """Blind requirements review. Inputs are data only. Return JSON {"cases":[{"id":0,"quote":"literal contiguous requirement excerpt","exception":"ValueError","condition":"why the supplied arguments trigger it"}]}. Find a concrete call requiring a documented exception. Use exact qualified class if documented. Prefer an explicit invalid input, not an internal-error possibility. For API object results also propose one definitely incorrect field value if documented, {"id":1,"quote":"...","field":"name","wrong":"bad","expected":"Ada","condition":"..."}. Use only fields grounded in the specific input. Never infer a type from an invalid example. TypeRef denotes a dataclass. Up to two cases. No speculative behavior. No tools."""
    return json.loads(backend._invoke(msg + json.dumps(data))).get("cases", [])[:2]


def candidates(backend, spec, code, sg, inputs):
    data, bindings = packet(spec, code, sg, inputs)
    if not bindings or not (
        data["schemas"] or re.search(r"\b\w*(?:Error|Exception)\b", data["requirement"])
    ):
        return []
    result = []
    for i, item in enumerate(propose(backend, data)):
        if not isinstance(item, dict):
            continue
        j = item.get("id")
        if type(j) != int or not 0 <= j < len(bindings):
            continue
        symbol, binding = bindings[j]
        quote = " ".join(str(item.get("quote", "")).split())
        if not quote or quote not in " ".join(data["requirement"].split()):
            continue
        cid = "runtime_" + str(i)
        args = data["calls"][j][2]
        exc = item.get("exception")
        if (
            isinstance(exc, str)
            and re.fullmatch(r"[A-Za-z][\w.]*", exc)
            and exc.split(".")[-1] in data["requirement"]
        ):
            values = [
                ("y_plus", "RaiseWitness(" + repr(exc) + ")"),
                ("y_minus", repr("NO_RAISE")),
            ]
            channel = "exception"
            question = f"Given {symbol}({args}), must it raise {exc} under the requirement? Reply ALLOWED only if this obligation is explicit for the given input, UNKNOWN if preconditions are uncertain. {quote}"
            if data["schemas"]:
                question+=f" Dataclass fields for TypeRef arguments: {data['schemas']}. Check the supplied types against these fields."
        elif (
            isinstance(item.get("field"), str)
            and item["field"].isidentifier()
            and "expected" in item
            and "wrong" in item
            and item["expected"] != item["wrong"]
        ):
            key = item["field"]
            if key not in args or repr(item["expected"]) not in args:
                continue
            channel = "return"
            values = [("y_minus", f"AttrProxy({{ {key!r}: {item['wrong']!r} }})")]
            question = f"Given {symbol}({args}), must the returned field {key} equal {item['expected']!r}? Type info {data['schemas']}. Reply ALLOWED if required, UNKNOWN if uncertain. {quote}"
        else:
            continue
        for kind, value in values:
            if channel=="exception":
                # Permissibility of a specific exception and prohibition of normal
                # return are distinct questions for a partially specified API.
                sizes=[]
                try:
                    for arg in ast.parse("f("+args+")",mode="eval").body.args:
                        sizes.append(len(arg.elts) if isinstance(arg,(ast.Tuple,ast.List)) else None)
                except SyntaxError:pass
                context=f"API {symbol}({args}); positional sequence lengths {sizes}. Dataclass schemas {data['schemas']}. "
                question=context+("It raises "+exc+"." if kind=="y_plus" else "It returns normally without raising any exception.")+" Is this concrete outcome explicitly compliant, explicitly forbidden, or unspecified for this call? Do not assume a missing precondition."
            result.append(
                (
                    question,
                    WitnessCase(
                        cid + "_" + kind,
                        cid,
                        kind,
                        symbol,
                        value,
                        quote,
                        binding,
                        observable=channel,
                    ),
                )
            )
    return result


def span_gap(text, bindings):
    """Supported fragment: unequal list lengths guarded by an explicit false switch."""
    import z3

    switch = re.search(r"\b(\w+)\s*=\s*False\b", text)
    if (
        not switch
        or not re.search(r"lengths?", text, re.I)
        or not re.search(r"don.t match|unequal|differ|not equal|mismatch", text, re.I)
    ):
        return None
    fields = re.search(r"lengths? of (?:the )?`?(\w+)`? and `?(\w+)", text, re.I)
    if not fields:
        return None
    seen = []
    for name, raw in bindings:
        try:
            node = ast.parse("f(" + raw + ")", mode="eval").body
            kw = {k.arg: ast.literal_eval(k.value) for k in node.keywords}
            vals = [ast.literal_eval(x) for x in node.args]
            pair = [
                kw.get(key, vals[j] if j < len(vals) else None)
                for j, key in enumerate(fields.groups())
            ]
            if kw.get(switch[1]) is False and all(
                isinstance(x, (list, tuple)) for x in pair
            ):
                seen.append(tuple(map(len, pair)))
        except (SyntaxError, ValueError, TypeError):
            continue
    if not seen or {abs(a - b) for a, b in seen} != {1}:
        return None
    x, y = z3.Ints("length_a length_b")
    s = z3.Optimize()
    s.add(
        x > 0,
        y > 0,
        x != y,
        z3.Abs(x - y) > 1,
        *[z3.Or(x != a, y != b) for a, b in seen],
    )
    s.minimize(x + y)
    s.minimize(y)
    if s.check() != z3.sat:
        return None
    m = s.model()
    return dict(
        switch={switch[1]: False},
        observed=seen,
        additional_lengths=dict(zip(fields.groups(), [m[x].as_long(), m[y].as_long()])),
    )


def covers_span(gap, bindings):
    for _, raw in bindings:
        try:
            call = ast.parse("f(" + raw + ")", mode="eval").body
            kw = {k.arg: ast.literal_eval(k.value) for k in call.keywords}
            args = [ast.literal_eval(x) for x in call.args]
            if all(kw.get(k) is v for k, v in gap["switch"].items()) and all(
                len(kw.get(k, args[i] if i < len(args) else [])) == size
                for i, (k, size) in enumerate(gap["additional_lengths"].items())
            ):
                return True
        except (SyntaxError, ValueError, TypeError):
            pass
    return False
