import json
import tempfile
import unittest
from pathlib import Path
import agents
from channel import save
from refine import resume
from test_spectrace import Toy, SPEC, MODULE, GOOD, SEARCH, WITNESS


class Revision(Toy):
    def ask(self,role,prompt,data,schema):
        self.calls.append(role)
        if role.startswith("scenario"):
            if "case['invalid']" in data["scene"]["module"]:
                return dict(note="wrong input key",edits=[dict(field="module",before="case['invalid']",after="case['args']")])
            return dict(note="keep",edits=[],probe="")
        assert "PRIVATE" not in str(data) and "process(" not in str(data)
        assert "case_contract" not in data
        if role=="oracle-search":
            assert set(data)=={"spec","project","judge","contract"}
            return dict(SEARCH)
        if role=="oracle-real" and data["current"]:
            assert data["current"][0]["judge_lines"]==[2]
        return dict(judge=self.revision,reason=SPEC)


class TestRefine(unittest.TestCase):
    def check(self,judge=GOOD,module=MODULE,revision=GOOD,checkpoint=False):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)/"v3"
            base.mkdir()
            s = Revision(td,judge,revision)
            scene = dict(module=module,witness=WITNESS)
            code = agents.certificate(scene,judge)
            (base/"final.py").write_text(code)
            save(base/"plan.json",dict(goals={"G0":{}}))
            save(base/"debug-chosen.json",dict(scene=scene))
            save(base/"draft.json",dict(contract="x.n and y.tone",judge=judge))
            save(base/"decision.json",dict(selected=False))
            save(base/"final-audit.json",agents.run(s,scene,judge))
            cache=None
            if checkpoint:
                cache=Path(td)/"previous"
                cache.mkdir()
                (cache/"final.py").write_text(code)
                save(cache/"cost.json",{})
                save(cache/"scenario-diagnose.json",dict(history=[dict(note="bad input key")]))
                ask=s.ask
                def finish(role,prompt,data,schema):
                    if role=="scenario-finish":
                        s.calls=[]  # Toy tracks role names, Session uses a numeric counter.
                        self.assertIn(module,prompt)
                        return dict(module=MODULE,witness="")
                    return ask(role,prompt,data,schema)
                s.ask=finish
            final = resume(s,base,"Toy",SPEC,"PRIVATE","PRIVATE",cache)
            self.assertEqual(code,(base/"final.py").read_text())
            rows=json.loads((s.dest/"final-audit.json").read_text())
            return final,s.calls,[r["status"] for r in rows]

    def test_real_violation_and_mixed(self):
        code,calls,status = self.check(revision="")
        self.assertEqual(code,agents.certificate(dict(module=MODULE),GOOD))
        self.assertEqual(status,["reject","pass"])
        self.assertEqual(calls,["scenario-diagnose","oracle-real","oracle-search"])

    def test_wrong_oracle(self):
        code,calls,status = self.check(GOOD.replace("in ('red','blue')","=='blue'"))
        self.assertIn(GOOD,code)
        self.assertEqual(status,["reject","pass"])
        self.assertEqual(calls[-1],"oracle-search")

    def test_wrong_input(self):
        code,calls,status = self.check(module=MODULE.replace("x = {'n':case['args']","x = {'n':case['invalid']"))
        self.assertIn(MODULE,code)
        self.assertEqual(status,["reject","pass"])

    def test_finish_investigation(self):
        code,_,status=self.check(module=MODULE.replace("x = {'n':case['args']","x = {'n':case['invalid']"),checkpoint=True)
        self.assertIn(MODULE,code)
        self.assertEqual(status,["reject","pass"])

    def test_passing_only(self):
        code,calls,status = self.check("def _judge(x,y): assert y['tone']")
        self.assertEqual(calls,["oracle-search","oracle-semantic"])
        self.assertIn(GOOD,code)
        self.assertEqual(status,["reject","pass"])
