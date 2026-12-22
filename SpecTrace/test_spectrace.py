import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import agents

SPEC = "Return either 'yes' or 'no'."
PROP = dict(quote=SPEC, claim="selection", inputs="n", pre="x['n'] > 0",
            focus="x['n'] == 2", stimulus="choose two", channel="return",
            method="", count=0, field="value", observation="response", op="one_of",
            expect="['yes','no']", rival="'maybe'")
MODULE = """
_milestones={'P0':'route'}
def route(n): return 'yes'
def process(n): return route(n) if n == 2 else 'yes'
target = process
def build_cases():
    for n in [1,2]:
        yield {'args':(n,), 'kwargs':{}}
def _inputs(case): return {'n':case['args'][0]}
def _extra(case,value,error): return {}
"""


class Toy:
    def __init__(self, dest, guard, test):
        self.dest, self.guard, self.test = dest, guard, test
        self.scenes = 0

    def ask(self, role, instructions, data, schema):
        if role == "requirement":
            return dict(properties=[PROP])
        if role == "scenario":
            self.scenes += 1
            if self.scenes == 1:
                return dict(module=MODULE.replace("[1,2]", "[1]"))
            assert data["missing"] == {"P0":"focus"}
            return dict(module=MODULE)
        assert role == "oracle" and set(data)=={"project","spec","case_contract","properties"}
        assert "process" not in str(data) and "observations" not in str(data)
        return dict(P0=dict(quote=SPEC, reason="explicit choice", supported=True,
                            guard=self.guard,test=self.test))

    def run(self, code):
        return subprocess.check_output([sys.executable,"-c", code], text=True)


class Test(unittest.TestCase):
    def test_graph(self):
        for guard, test, tag in [("True","bool(y)","weak"),("True","y=='yes'","strong"),
                                 ("False","y in e","unexecuted"),("True","assert y in e","kill"),("True","y in e","kill")]:
            with self.subTest(tag=tag), tempfile.TemporaryDirectory() as td:
                s = Toy(Path(td), guard, test)
                code = agents.generate(s, "toy", SPEC, "", "")
                read = lambda name:json.loads((s.dest/(name+".json")).read_text())
                self.assertEqual(s.scenes, 2)
                a = read("audit")[1]["props"]["P0"]
                self.assertIn(tag, [t["tag"] for t in a["edits"]])
                self.assertEqual(read("decision")["selected"], [] if tag=="kill" else ["P0"])
                if tag != "kill":
                    self.assertEqual([t["tag"] for t in read("verified")[1]["props"]["P0"]["edits"]],
                                     ["kill","accept"])
                ns = {}
                exec(code, ns)
                case = list(ns["build_cases"]())[1]
                ns["check_case"](case)
                ns["target"] = lambda n: "no"
                ns["check_case"](case)
                ns["target"] = lambda n: "maybe"
                self.assertRaises(AssertionError, ns["check_case"], case)

    def test_activation(self):
        props = [dict(PROP, id="P0", grounded=True, licensed=True)]
        s = Toy(None, "", "")
        rows = agents.execute(s, MODULE.replace("return 'yes'", "return 'wrong'"),props)
        self.assertFalse(rows[0]["props"]["P0"]["activated"])
        self.assertTrue(rows[1]["props"]["P0"]["activated"])
        rows = agents.execute(s, MODULE, [dict(props[0], field="unknown")])
        self.assertEqual(agents.gaps(props, rows), {"P0":"observed"})

    def test_no_unsupported_permission(self):
        props = agents.requirement(lambda *a:dict(properties=[PROP]), {"spec":"If allowed, "+SPEC})["props"]
        self.assertFalse(props[0]["licensed"])
        import replay
        import witness
        replay._satisfies = witness._satisfies
        self.assertEqual(replay._licensed(props[0],"yes",["yes","no"]),[])
        self.assertFalse(replay._admissible("rival", {"a":1},{"a":2}))
        self.assertFalse(replay._admissible("rival", [1,2],[2,3]))

    def test_preserve_other_laws(self):
        props = [dict(PROP,id="P0",grounded=True,licensed=True),
                 dict(PROP,id="P1",grounded=True,licensed=False,op="equal",expect="'yes'")]
        checks = agents.checks(props, {k:dict(test="bool(y)", guard="True") for k in ["P0","P1"]}, set(), True)
        rows = agents.execute(Toy(None,"",""), MODULE, props, checks)
        self.assertEqual(rows[1]["props"]["P0"]["edits"], [])

    def test_schema_reference(self):
        q = 'On error,\nreturn "negative".'
        def ask(role, prompt, data, schema):
            self.assertEqual(schema["properties"]["P0"]["properties"]["quote"]["enum"], ["P0"])
            return {"P0":dict(quote="P0",supported=True,test="y==e",guard="True")}
        d = agents.assertions(ask,dict(spec=q),[dict(PROP,id="P0",quote=q)])
        self.assertEqual(d["P0"]["quote"], q)
        self.assertNotIn("excluded", d["P0"])

    def test_coverage_obligations(self):
        self.assertEqual(len(list(agents.obligations("color : str or None, optional"))),1)
        self.assertTrue(list(agents.obligations("If both __compare__ methods return NotImplemented.")))
        self.assertFalse(list(agents.obligations("Score is the maximum.")))

    def test_contrast(self):
        p = dict(PROP, id="P0", rival="'yes'")
        rows = agents.execute(Toy(None,"",""), MODULE, [p])
        self.assertEqual(agents.gaps([p], rows), {"P0":"focus"})

    def test_monitor(self):
        import witness
        class Arg:
            def compare(self): return NotImplemented
        case = dict(args=[Arg()], kwargs={})
        p = dict(PROP,id="P0",channel="protocol",method="compare",count=2)
        prev = Arg.compare
        with witness._monitor(case,[p]) as events:
            case["args"][0].compare()
            self.assertFalse(witness._active(p, dict(events=events)))
            case["args"][0].compare()
            self.assertTrue(witness._active(p, dict(events=events)))
        self.assertIs(prev, Arg.compare)
