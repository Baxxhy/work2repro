PLAN="""Design up to 3 concrete, high-value independent cases from the ORIGINAL documentation.
Start with a plausible subtle wrong behavior. Choose realizable input where that error matters
and one observable outcome is decidable from the requirement (e.g. choose a small exactly solvable
instance, avoid masking by unrelated flags). Include a core normal behavior, not just invalid inputs.
Do not just check broad type or range when an exact answer or stronger relation can be derived.
Use object identity, state, order, exceptions, outputs etc via a meaningful scalar observation y.
For exception outcomes, observe class name or 'normal', never just whether a test passed.
Use a single scalar even for a complex result, e.g. join ordered labels or measure a property.
Change ONE word/obligation of each quoted requirement to a nearby wrong requirement, then
write a second rule for that changed text evaluated on the SAME scenario.
JSON {"cases":[{"quote":"verbatim substring","input":"specific call, fixture, options and state",
"observe":"what scalar to read, not an expected answer","type":"bool|int|real|str",
"rule":"predicate on y for the original", "changed":"minimally changed natural language",
"alternative":"predicate for the changed requirement","why":"short derivation"}]}.
Use Python predicates with ONLY y, literals, comparisons, parentheses, and/or/not. Precompute
constants. No function calls. Use True and False in formulas. Use JSON strings for formulas."""

BLIND="""Independently judge each concrete observation against ONLY the ORIGINAL documentation,
not common implementation habits. No test assertions or proposed formulas are given.
Classify each sample value and add a realistic valid value and a plausible near-miss violating
one obligation while keeping its other salient features. A possible but unsupported answer
is unknown. Provide a reason tied to the input. If a scenario does not trigger the stated behavior
say so. Independently write the strongest justified local predicate in y from the original, only
comparisons of y with literals, and/or/not, True/False. Never guess exact wording or implementation.
JSON {"reviews":[{"i":0,"finding":"short derivation or invalid premise","rule":"...","witnesses":[
{"value":true,"verdict":"allow|reject|unknown","reason":"brief"}]}]}. Use actual scalar JSON values
of the declared type. An empty set of certain witnesses is fine."""

DIRECT="""You are an expert engineer. Read the requirements and public signatures. Plan up to three
independent tests likely to expose real defects, with concrete inputs, nontrivial outcomes justified by
the documentation, and important edge cases. Return JSON {"plan":"your concise plan"}."""

WRITE="""Write an executable test module with all needed imports for these requirements.
Use real target calls. No source inspection, network, shell, skip, or patching the target.
Write a focused suite of up to three independent scenarios. Respect documented behavior and
avoid invented requirements. Use the provided case plan when present. In a conflict trust the
original text. Return native Python. """

FORMAT="""Use each provided zero-based index i. Define one pure def accept_0(y): returning a Python
bool for case 0, accept_1 for case 1 etc. Each accept_i must use only y, literals and Python builtins,
no imports, external names or extra arguments. For each i, define def observe_i() returning the actual
scalar from a real call on that exact input (observe_i(case) if SG). For exceptions catch only around
the target call, return the exception class name or 'normal'. No other tests, wrappers or assertions.
The framework will emit assert accept_i(observe_i(...)) for you. Keep the observation faithful and
never replace it with the expected value. Respect the revised rule if supplied. """

SG="""SG: Define a module-level callable target, the real imported target or a thin wrapper calling
the entry. Each scenario needs a make_i() function returning dict(args=tuple, kwargs=dict).
observe_i(case) must actually call target(*case['args'], **case['kwargs']). Use setup as needed.
Do not define build_cases or check_case; they are compiled automatically. """
TE="""TE: Ordinary importable Python. Keep any setup local, no injected fixtures. """
CRITIQUE="""Review this Python test suite for real bug detection and correctness, based on the documentation.
Point out missed edge conditions, unsupported claims or broken calls. JSON {"review":"your review"}."""
EDIT="""You are revising your own test. Decide if a concrete fix is needed. If so return the whole
improved module. Otherwise return just KEEP. Do not remove an obligation or weaken a justified assertion.
Repair the exact faulty check or setup when indicated. Use only the provided facts. """
