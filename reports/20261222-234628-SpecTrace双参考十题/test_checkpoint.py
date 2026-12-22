import json,sys,unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/"SpecTrace" if (root/"SpecTrace").exists() else root/"publication/work2repro/SpecTrace"))
from checkpoint import restore

def dump(p,obj):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(obj))

class Recovery(unittest.TestCase):
    def test_recover_expanded(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            d=p/"run"
            d.mkdir()
            s=SimpleNamespace(dest=d)
            dump(p/"01-requirement/answer.json",dict(properties=[dict(rule="branch")]))
            dump(p/"02-scenario/answer.json",dict(factory="def build_cases():yield dict(args=(True,),kwargs={})",projection=""))
            dump(p/"02-scenario/request.json",dict(data=dict(history=[],turns_left=8)))
            dump(p/"cost.json",dict(input_tokens=100))
            dump(p/"chosen.json",dict(expanded=True,step=0,missing=[]))
            dump(p/"witness0.json",dict(edits=[[0,"args",0,False]]))
            dump(p/"expanded0.json",dict(rows=[{},{}],api={"name":"foo"}))
            restore(s,p)
            self.assertEqual(s.calls,2)
            self.assertEqual(s.cost,dict(input_tokens=100))
            self.assertEqual(s.checkpoint[1][0],(0,0))
            ns={}
            exec(s.checkpoint[1][1]["factory"],ns)
            self.assertEqual([c["args"][0] for c in ns["build_cases"]()],[True,False])
            self.assertEqual(s.plan("requirement","",{},{}),dict(properties=[dict(rule="branch")]))

if __name__=="__main__":unittest.main()
