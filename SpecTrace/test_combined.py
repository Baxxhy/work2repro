"""Generic graph regression checks. No benchmark identifiers or repositories."""
import json
import tempfile
import unittest
from pathlib import Path
import agents, combined
from test_spectrace import GOOD, SPEC, MODULE, SEARCH, WITNESS, Toy


class Experiment(Toy):
    def ask(self,role,prompt,data,schema):
        self.calls.append(role)
        if role=="requirement":
            return dict(goals=[dict(behavior=SPEC,quote=SPEC,competitor="green")])
        if role=="scenario-locate":
            return dict(note="public dispatch",binding=MODULE.split("def build_cases")[0],probe="")
        if role in ("scenario","debug"):
            if role=="debug":
                assert "PRIVATE" in str(data)
                return dict(finish=True,module="",probe="")
            return dict(module=MODULE,witness=WITNESS,finish=True)
        assert "PRIVATE" not in str(data) and "def process" not in str(data)
        if role=="oracle":
            assert data["public_api"]["parameters"]==[["n","POSITIONAL_OR_KEYWORD",False]]
            return dict(judge=self.draft,contract="x.n, y.tone")
        if role=="oracle-contrast":
            assert "judge" not in data
            return dict(SEARCH)
        if role=="oracle-search":
            return dict(SEARCH)
        if role=="oracle-review":
            if data["current"]:
                assert data["current"][0]["statement"][0].startswith("assert")
            return dict(judge=GOOD,reason=SPEC)
        if role=="oracle-confirm":
            assert data["candidate"]["replays"][0]["outcomes"]
            return dict(adopt=True,reason=SPEC)
        raise ValueError(role)


class Combined(unittest.TestCase):
    def test_partial_repair_keeps_progress(self):
        class Repair(Toy):
            def ask(self,role,prompt,data,schema):
                assert role=="scenario-observe"
                self.calls.append(role)
                code="def _observe"+MODULE.split("def _observe")[-1]
                if len(self.calls)==1:
                    return dict(observe=code.replace("'tone'","'pending'"))
                assert "'pending'" in prompt and "KeyError" in str(data["failures"])
                return dict(observe=code)
        with tempfile.TemporaryDirectory() as td:
            s=Repair(td,GOOD)
            scene=dict(module=MODULE.replace("'tone'","'color'"),witness=WITNESS)
            state=dict(scene=scene,judge=GOOD,contract="",rows=agents.run(s,scene,GOOD))
            fixed=combined.repair_observer(s,{},state)
            self.assertEqual(fixed["scene"]["module"],MODULE)
            self.assertEqual([r["status"] for r in fixed["rows"]],["reject","pass"])

    def test_runtime_repair_preserves_failure(self):
        from channel import save
        class Repair(Toy):
            def ask(self,role,prompt,data,schema):
                assert role=="scenario-finish" and GOOD in prompt
                return dict(module=MODULE,witness=WITNESS)
        with tempfile.TemporaryDirectory() as td:
            s=Repair(td,GOOD)
            scene=dict(module=MODULE.replace("'tone'","'color'"),witness=WITNESS)
            save(s.dest/"debug-chosen.json",dict(scene=scene))
            save(s.dest/"draft.json",dict(contract="x.n and y.tone"))
            save(s.dest/"plan.json",dict(goals={"G0":{}}))
            save(s.dest/"final-audit.json",agents.run(s,scene,GOOD))
            code=combined.repair_runtime(s,agents.certificate(scene,GOOD),SPEC,"")
            self.assertEqual(code,agents.certificate(dict(module=MODULE),GOOD))
            self.assertEqual([r["status"] for r in json.loads((s.dest/"final-audit.json").read_text())],["reject","pass"])
            self.assertEqual(combined.repair_runtime(s,code,SPEC,""),code)

    def test_failed_binding_still_runs_probe(self):
        class Probe(Toy):
            def ask(self,role,prompt,data,schema):
                if not data["history"]:
                    return dict(binding="target = unknown",probe="print('found')",note="")
                last=data["history"][-1]
                assert "NameError" in last["binding_result"] and "found" in last["probe_result"]
                return dict(binding="target = len",probe="",note="")
        with tempfile.TemporaryDirectory() as td:
            api=combined.locate(Probe(td,GOOD),{}, {})["api"]
            self.assertEqual(api["name"],"len")

    def test_checkpoint(self):
        from restart import with_checkpoint
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"pilot"
            p.mkdir()
            (p/"draft.json").write_text("{}")
            (p/"cost.json").write_text("{}")
            (p/"final.py").write_text("unchanged")
            resume=with_checkpoint(lambda s:"fresh",p,timeout=1)
            self.assertEqual(resume(Toy(td,GOOD)),"fresh")
            (p/"entry.json").write_text("{}")
            self.assertEqual(resume(Toy(td,GOOD)),"unchanged")

    def test_graph(self):
        for expr in ["bool(y['tone'])","y['tone']=='blue'"]:
            with self.subTest(expr=expr),tempfile.TemporaryDirectory() as tmp:
                s=Experiment(tmp,"def _judge(x,y):\n    assert "+expr)
                code=combined.generate(s,"toy",SPEC,"PRIVATE","PRIVATE")
                self.assertIn(GOOD,code)
                self.assertNotIn("def _pairs",code)
                self.assertEqual(s.calls[-1],"oracle-confirm")
                self.assertEqual([r["status"] for r in json.loads((s.dest/"final-audit.json").read_text())],
                                 ["reject","pass"])

    def test_peers_must_exist(self):
        s=Experiment(".",GOOD)
        s.inspect_checks=True
        predicate=WITNESS.replace("x['n']==1","x['n']==1 and any(u['n']==0 for u in peers)")
        for seq,ok in (("[1]",False),("[1,0]",True)):
            rows=agents.run(s,dict(module=MODULE.replace("[0,1]",seq),witness=predicate),GOOD)
            self.assertEqual(rows[0]["witness"]["G0"],[ok,True,True])

    def test_failure_location_and_skip(self):
        s=Experiment(".",GOOD)
        s.inspect_checks=True
        judge="def _judge(x,y):\n    if x['n']==0:\n        assert y['tone']=='red'\n"
        scene=dict(module=MODULE,witness=WITNESS)
        rows=agents.run(s,scene,judge)
        self.assertEqual(rows[1]["audit"]["actual"],["skip"])
        failure,=combined.diagnostics(rows,scene,judge)
        self.assertEqual(failure["statement"],["assert y['tone']=='red'"])
        self.assertNotIn("PRIVATE",str(failure))
