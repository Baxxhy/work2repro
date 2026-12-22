import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import agents
import witness
import replay

class TestMechanisms(unittest.TestCase):
    def test_witness(self):
        for rule,vals,expect in [
            ("dedup",([1,2,1],None),["duplicate"]),
            ("dedup",([1,2],None),[]),
            ("override",(2,2),["default"]),
            ("override",(3,2),["override"]),
            ("left_join",([1,2],[1]),["unmatched","matched"]),
            ("equality",([1,2,3],[1,9,3]),["only-1"]),
            ("equality",([1,2,3],[1,9,0]),[])]:
            self.assertEqual(witness.holds(dict(rule=rule,width=3),(True,*vals)),expect)
            self.assertEqual(witness.holds(dict(rule=rule,width=3),(False,*vals)),[])

    def test_expansion(self):
        p=[dict(id="P",rule="boundary")]
        src="def build_cases():yield dict(args=(0,),kwargs={})"
        env={}
        exec(src,env)
        def measure():
            return witness.measure(p,abs,env["build_cases"],lambda c:{"P":(True,c["args"][0],0)})
        result=measure()
        self.assertEqual(len(result["missing"]),2)
        exec(witness.expand(src,result["edits"]),env)
        self.assertFalse(measure()["missing"])

    def test_bidirectional(self):
        text="Returns either 'red' or 'blue'."
        allowed=replay.alternatives(text,dict(quote=text))
        self.assertEqual(allowed,("red","blue"))
        self.assertFalse(replay.alternatives("unspecified",dict(quote=text)))
        self.assertFalse(replay.alternatives(text+" if enabled",dict(quote=text[:-1])))
        def weak(c,o):assert o["color"]
        def strong(c,o):assert o["color"]=="red"
        def right(c,o):assert o["color"] in allowed
        def laws(c,o):return {"P":(o["color"] in allowed,"color",None)}
        r=replay.audit({},dict(color="red",extra=8),[weak,strong,right],laws,{"P":allowed})
        self.assertEqual(r["edits"][0]["outcomes"],["weak","kill","kill"])
        self.assertEqual(r["edits"][1]["outcomes"],["accept","strong","accept"])
        self.assertEqual(len(replay.audit({},dict(color="red"),[strong],laws,{"P":[]})["edits"]),1)
        def overlap(c,o):return dict(laws(c,o),Q=(o["color"]=="red","color",None))
        self.assertFalse(replay.audit({},dict(color="red"),[strong],overlap,{"P":allowed})["edits"])

    def test_range(self):
        text="Returns any integer in [1, 5]."
        permits=replay.alternatives(text,dict(quote=text))
        self.assertEqual(replay.licensed(3,permits),[2,4])
        def laws(c,o):return {"P":(1<=o["n"]<=5,"n",None)}
        def judge(c,o):assert o["n"]==3
        row=replay.audit({},dict(n=3),[judge],laws,{"P":permits})
        self.assertEqual([e["outcomes"][0] for e in row["edits"]],["kill","strong"])

    def test_bad_ref_and_exception(self):
        def laws(c,o):return {"P":(o["x"] is True,"x",True)}
        def broken(c,o):return o["missing"]
        def right(c,o):assert o["x"]
        row=replay.audit({},dict(x=False),[broken,right],laws,{"P":[]})
        self.assertEqual(row["edits"][0]["outcomes"],["unknown","kill"])
        self.assertFalse(agents.improves([row]))

    def test_graph(self):
        text="Returns either 'red' or 'blue'."
        class Stub:
            def run(self,code):
                return subprocess.check_output([sys.executable,"-c",code],text=True)
            def ask(self,role,instructions,data,schema):
                if role!="scenario":
                    assert "SECRET" not in str(data)
                    assert "history" not in data
                return {
                    "requirement":dict(properties=[dict(rule="branch",quote=text,claim=text)]),
                    "scenario":dict(factory="def target(b):return 'red' # SECRET\ndef build_cases():yield dict(args=(True,),kwargs={})",projection="def _facts(case):return {'P0':(True,case['args'][0],None)}",probe=""),
                    "oracle":dict(support="from contextlib import contextmanager\n@contextmanager\ndef _setup(case):yield {}\ndef _observe(ctx,value,error):return {'color':value}",judge="def _judge(ctx,obs):assert obs['color']=='red'"),
                    "oracle-law":dict(P0=dict(guard="isinstance(ctx['args'][0], bool)",test="obs['color'] in ('red','blue')",field="color",expected="None")),
                    "oracle-revise":dict(judge="def _judge(ctx,obs):assert obs['color'] in ('red','blue')")}[role]
        with tempfile.TemporaryDirectory() as td:
            s=Stub()
            s.dest=Path(td)
            code=agents.generate(s,"example",text,"case","guide")
            self.assertTrue(json.loads((s.dest/"decision.json").read_text())["accepted"])
            self.assertNotIn("_laws",code)
            self.assertIn("_st_original",code)
            exec(code+"\nfor c in build_cases():check_case(c)",{})

if __name__=="__main__":unittest.main()
