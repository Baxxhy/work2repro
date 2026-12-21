"""Text-level fidelity checks, isolated from generated tests."""

import re
from dataclasses import replace
from .epistemic import HAS_Z3

STRONG = re.compile(
    r"\b(?:must|shall|never|always|only|returns?|raises?|rejects?|requires?|default|at least|at most|cannot|should|if|unless)\b|必须|至少|至多|禁止|不得|默认|抛出|返回|[<>]=?",
    re.I,
)
EXAMPLE = re.compile(r"^(?:e\.g\.|for example\b|>>>|examples?\b|例如|示例)", re.I)


def fragments(text):
    example = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if re.match(r"^examples?\s*:?$|^(示例|例子)[：:]?$", line, re.I):
            example = True
            continue
        if example and (
            line.startswith(("Function/Method:", "## ", "File Path:"))
            or re.fullmatch(r"[A-Za-z ]+:", line)
        ):
            example = False
        if example or EXAMPLE.match(line):
            continue
        line = re.split(r"\s+(?:e\.g\.|for example\b|例如)", line, flags=re.I)[0]
        for item in re.split(
            r"(?<=[.!?。；;])\s+|(?<=[。；])|\s*,\s*(?=(?:if |unless |若|否则))",
            line,
            flags=re.I,
        ):
            if item.strip():
                yield item.strip()


def normalize(text):
    return " ".join(text.casefold().split())


def relevant(spec):
    entries = {
        ep.split(":")[-1].split("(")[0].split(".")[-1].strip()
        for ep in spec.entry_points
    }
    for text in [spec.requirement, spec.public_docs]:
        keep = True
        for line in text.splitlines():
            m = re.match(
                r"^\s*(?:Function/Method:\s*(?:[^:\n]+:\s*)?|(?:async )?def\s+|class\s+)([\w.]+)",
                line,
            )
            if m:
                keep = not entries or m[1].split(".")[-1] in entries
            if keep:
                yield line


def residuals(spec, part):
    quotes = [normalize(c.quote) for c in part.must_hold if c.quote.strip()]
    claims = []
    missing = []
    for piece in fragments("\n".join(relevant(spec))):
        if len(piece.rstrip(" :")) < 5 or not STRONG.search(piece):
            continue
        key = normalize(piece)
        if any(q in key or key in q for q in quotes):
            claims.append(piece)
        else:
            missing.append(piece)
    return list(dict.fromkeys(claims)), list(dict.fromkeys(missing))


def text_variants(text):
    """Remove one normative span, or change exactly one semantic operator."""
    seen = set()
    for span in fragments(text):
        if not STRONG.search(span) or span in seen or len(span) < 5:
            continue
        seen.add(span)
        yield "delete", span, text.replace(span, "", 1)
        for pattern, sub in [
            (r"\bat least\b", "more than"),
            (r"\bat most\b", "less than"),
            (r"\band\b", "or"),
            (r"\bor\b", "and"),
            ("至少", "大于"),
            ("至多", "小于"),
            ("<=", "<"),
            (">=", ">"),
            (r"default(\s*[=:]?\s*)true", r"default\1False"),
            (r"default(\s*[=:]?\s*)false", r"default\1True"),
        ]:
            changed = re.sub(pattern, sub, span, count=1, flags=re.I)
            if changed != span:
                yield "change", span, text.replace(span, changed, 1)


def equivalent(a, b):
    def signature(p):
        return sorted(
            (
                c.target_symbol,
                c.precondition,
                c.observable,
                c.domain,
                c.input_type or "",
                c.input_domain,
                c.value_type,
                c.relational_law,
                c.necessary_predicate,
                c.observable_effect
                if not (c.necessary_predicate or c.relational_law)
                else "",
            )
            for c in p.must_hold
        )

    if signature(a) == signature(b):
        return True
    if not HAS_Z3 or len(a.must_hold) != len(b.must_hold):
        return None
    import z3
    from .spec_verifier import symbolic

    other = {c.clause_id: c for c in b.must_hold}
    if not other:
        return None
    for c in a.must_hold:
        d = other.get(c.clause_id)
        if d is None or any(
            getattr(c, k) != getattr(d, k)
            for k in (
                "target_symbol",
                "precondition",
                "observable",
                "domain",
                "input_type",
                "input_domain",
                "value_type",
            )
        ):
            return None
        if not (c.relational_law or c.necessary_predicate) or not (
            d.relational_law or d.necessary_predicate
        ):
            return None
        try:
            y, encode = symbolic(c)

            def pred(q):
                return z3.And(
                    *[
                        encode(law)
                        for law in (q.relational_law, q.necessary_predicate)
                        if law
                    ]
                )

            solver = z3.Solver()
            solver.set(timeout=500)
            solver.add(encode(c.domain), z3.Xor(pred(c), pred(d)))
            if solver.check() != z3.unsat:
                return None
        except (ValueError, TypeError, SyntaxError, z3.Z3Exception):
            return None
    return True


def deletion_audit(spec, part, translate):
    reports = []
    for kind, span, text in text_variants(spec.requirement):
        alt = translate(replace(spec, requirement=text))
        same = equivalent(part, alt)
        reports.append(dict(kind=kind, span=span, unchanged=same is True))
    return reports
