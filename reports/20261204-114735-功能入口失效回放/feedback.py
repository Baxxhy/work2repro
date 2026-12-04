from concurrent.futures import ThreadPoolExecutor
import generate as g
import json
base=g.spec["CoreWCF"];g.spec={}
for n in (1,2):
    previous=json.loads((g.P/f"CoreWCF-{n}.json").read_text())['source']
    record=json.loads((g.P/f"luna{n}-reference.json").read_text())
    g.spec[f"retry{n}"]=base+"\nYour preceding test and its build/test output follow. Revise the test to validate the requested behavior; keep the same output schema.\n"+previous+"\n"+json.dumps(record)
with ThreadPoolExecutor(2) as pool:list(pool.map(g.generate,[(f"retry{n}",n) for n in (1,2)]))
