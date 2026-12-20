"""One subprocess per arm, so failed imports cannot pollute later arms."""
import json,sys,subprocess as sp
packet=json.load(sys.stdin);result={k:{} for k in packet}
for a in dict.fromkeys(a for x in packet.values() for a in x):
 p={k:{a:r[a]} for k,r in packet.items() if a in r}
 out=json.loads(sp.check_output([sys.executable,'-B','-c',worker],input=json.dumps(p),text=True,timeout=110))
 for k,r in out.items():result[k].update(r)
print(json.dumps(result))
