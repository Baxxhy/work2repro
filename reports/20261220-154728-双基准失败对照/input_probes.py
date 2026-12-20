"""Post-hoc input probes only. Never contribute to benchmark scores."""
from engine4 import evaluate,save,P,shutil,cf,json,sys
import hashlib,re
x={r['task']:r for r in json.load(open('lite517/merged.json'))}
def one(k):
 r=x[k];src=P(r['path']).parent;d=P(sys.argv[1])/k;d.mkdir(exist_ok=True,parents=True)
 for f in ['meta.json','mounts.json','settings.json']:
  if (src/f).exists():shutil.copyfile(src/f,d/f)
 before=(src/'test_generated.py').read_text()
 assert hashlib.sha256(before.encode()).hexdigest()==r['test_sha']
 if k=='0253-000':
  more='\n\ndef test_diagnostic_prefix_joiner():\n    assert demojize("\\u200dHello").endswith("Hello")\n'
 else:
  a=before.index('def test_ignored_json_body_key_does_not_affect_key')
  b=before.index('def test_',a+4)
  more='\n\n'+before[a:b].replace('def test_ignored_json','def test_diagnostic_charset_json').replace('        json={','        headers={"Content-Type": "application/json; charset=utf-8"},\n        json={')
  assert more.count('charset=utf-8')==2
 (d/'test_generated.py').write_text(before+more)
 s=evaluate(d)
 for side in ['base','head']:
  old=r['score'][side];new=s[side]
  assert all(new[c]==v for c,v in old.items()) and len(new)==len(old)+1
  key,=set(new)-set(old)
  print(k,side,'original_unchanged',len(old),'new_case',new[key],flush=True)
 save(d/'score.json',s)
with cf.ThreadPoolExecutor(2) as p:
 list(p.map(one,['0253-000','0395-001']))

