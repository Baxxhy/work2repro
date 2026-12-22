"""Toy contracts exercise the real LangGraph cycle and Python replay without project data."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import agents

SPEC="Return either 'red' or 'blue'."
GOOD="def _judge(x, y):\n    assert y['tone'] in ('red','blue')"
MODULE="""def process(n):
    return 'red' if n else 'PRIVATE'
target = process
def build_cases():
    for n in [0,1]:
        yield {'args':(n,), 'kwargs':{}}
def _observe(case):
    x = {'n':case['args'][0]}
    return x, {'tone':target(*case['args'], **case['kwargs'])}
"""
WITNESS="""def _witness(x,y):
    return {'G0': (x['n']==1, 'tone' in y, isinstance(y['tone'],str))}
"""
SEARCH=dict(generator="""def _pairs(x,y):
    yield 'a', ['tone'], 'red', 'green'
    yield 'b', 'tone', 'red', 'blue'
""",contrasts=[dict(id=k,kind=t,argument="specified choices",quote=SPEC)
               for k,t in (("a","violation"),("b","freedom"))])


class Toy:
    def __init__(self, dest, draft, revision=GOOD):
        self.dest,self.draft,self.revision=Path(dest),draft,revision
        self.calls=[]

    def run(self, program):
        p=subprocess.run([sys.executable,"-c",program],capture_output=True,text=True)
        return p.stdout+p.stderr

    def ask(self, role, prompt, data, schema):
        self.calls.append(role)
        if role in ("scenario","debug"):
            if role=="debug":
                assert "PRIVATE" in str(data)
                return dict(module="",probe="",finish=True)
            initial=not data["history"]
            if not initial:
                assert data["history"][-1]["execution"]["missing"]=={"G0":"input"}
            return dict(module=MODULE.replace("[0,1]","[0]") if initial else MODULE,
                        witness=WITNESS,finish=True)
        assert "PRIVATE" not in str(data) and "process(" not in str(data) and "case_contract" not in data
        if role=="requirement":
            return dict(contract="x.n and y.tone",goals=[dict(behavior="private plan")])
        if role=="oracle-search":
            assert "private plan" not in str(data)
            return dict(SEARCH)
        return dict(contract="x.n and y.tone",judge=self.draft if role=="oracle" else self.revision)


class Test(unittest.TestCase):
    def graph(self, draft, revision=GOOD):
        with tempfile.TemporaryDirectory() as td:
            s=Toy(td,draft,revision)
            code=agents.generate(s,"toy",SPEC,"","")
            final=json.loads((s.dest/"final-audit.json").read_text())
            decision=json.loads((s.dest/"decision.json").read_text())
            self.assertEqual(s.calls[-1],"debug")
            self.assertNotIn("def _pairs",code)
            self.assertNotIn("def _witness",code)
            return final,decision,code

    def test_weak_and_strong(self):
        for expr,tag in [("bool(y['tone'])","weak"),("y['tone']=='red'","strong")]:
            with self.subTest(expr=expr):
                rows,d,code=self.graph("def _judge(x,y):\n    assert "+expr)
                self.assertIn(tag,str(d["feedback"]))
                self.assertTrue(d["selected"])
                self.assertIn(GOOD,code)
                self.assertEqual(rows[0]["status"],"reject")
                self.assertEqual(rows[1]["audit"]["pairs"][0]["results"],[["pass","reject"]])
                self.assertEqual(rows[1]["audit"]["pairs"][1]["results"],[["pass","pass"]])

    def test_skip(self):
        _,d,_=self.graph("def _judge(x,y):\n    if x['n']==0: assert y['tone']")
        self.assertTrue(d["selected"])
        self.assertIn("unexecuted",str(d["feedback"]))

    def test_debug_preserves_judge(self):
        with tempfile.TemporaryDirectory() as td:
            class Fix(Toy):
                def ask(self,role,prompt,data,schema):
                    assert role=="debug"
                    assert data["history"][0]["execution"]["errors"]==2
                    return dict(module=MODULE,witness=WITNESS,finish=True)
            broken=MODULE.replace("case['args'][0]","case['bad']")
            state=dict(scene=dict(module=broken,witness=WITNESS),goals={"G0":{}},contract="",judge=GOOD)
            result=agents.scenario(Fix(td,GOOD),{},"",state)
            self.assertIn(GOOD,result["code"])
            self.assertNotIn("case['bad']",result["code"])
            self.assertEqual(json.loads((Path(td)/"final-audit.json").read_text())[0]["status"],"reject")

    def test_independent_reconstruction(self):
        class Construct(Toy):
            def ask(self,role,prompt,data,schema):
                if role=="oracle-search":
                    return dict(generator="def _pairs(x,y): return iter(())",contrasts=[])
                if role=="oracle-contrast":
                    assert set(data)=={"spec","project","contract"}
                    return dict(SEARCH)
                return super().ask(role,prompt,data,schema)
        with tempfile.TemporaryDirectory() as td:
            s=Construct(td,"def _judge(x,y): assert y['tone']")
            code=agents.generate(s,"toy",SPEC,"","")
            self.assertIn(GOOD,code)
            self.assertTrue(json.loads((s.dest/"decision.json").read_text())["selected"])

    def test_no_tradeoff(self):
        _,d,_=self.graph("def _judge(x,y):\n    assert bool(y['tone'])",
                         "def _judge(x,y):\n    assert y['tone']=='red'")
        self.assertFalse(d["selected"])

    def test_correct(self):
        rows,d,code=self.graph(GOOD)
        self.assertFalse(d["selected"])
        self.assertFalse(rows[0]["audit"]["pairs"])
        self.assertEqual(rows[1]["witness"]["G0"],[True,True,True])
        self.assertIn(GOOD,code)

    def test_local_only(self):
        import replay,copy
        replay.copy=copy
        self.assertFalse(replay._local({"n":1},{"n":2}))
        self.assertFalse(replay._local(["red","blue"],["blue","red"]))
        base={"a":({"b":1},)}
        self.assertEqual(replay._patch(base,["a",0,"b"],2),{"a":({"b":2},)})
        self.assertEqual(base["a"][0]["b"],1)

    def test_non_assert_errors(self):
        s=Toy(".",GOOD)
        scene=dict(module=MODULE.replace("case['args'][0]","case['absent']"),witness=WITNESS)
        self.assertEqual(agents.run(s,scene,GOOD)[0]["status"],"error")

    def test_witness_same_case(self):
        rows=[{"witness":{"A":[True,False,True]}},{"witness":{"A":[False,True,True]}}]
        self.assertEqual(agents.gaps(["A"],rows),{"A":"activation"})
