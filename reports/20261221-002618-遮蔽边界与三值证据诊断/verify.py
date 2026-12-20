from diagnose import *
from compare import sg as sg_score,te as te_score
import sys
for l in P('诊断冻结-12-21.txt').read_text().splitlines():
 d,n=l.split('  ');assert hashlib.sha256(P(n).read_bytes()).hexdigest()==d,n
for f in P('.').glob('*.py'):compile(f.read_text(),f.name,'exec')
for q in read('suites.json').values():assert set(q)=={'text','code'}
assert not any(word in P(f).read_text() for f in ('probe.py','probe_child.py','maskinfo.py','sgbase.py') for word in ['gold_patch','mutant_patch','code_mapping','评测标签'])
assert len(read('suites.json'))==9 and len(read('te.json'))==11
exceptions();sg();freedom()
for l in P('诊断冻结-12-21.txt').read_text().splitlines():
 d,n=l.split('  ');assert hashlib.sha256(P(n).read_bytes()).hexdigest()==d,n
sg_score();te_score()
s=rows('SG逐例');t=rows('TE逐例');e=rows('异常判定')
assert len(s)==len({(v['task'],v['idx'])for v in s})==35
assert len(t)==len({(v['task'],v['idx'])for v in t})==124
assert len(e)==37 and len({(v['task'],v['idx'])for v in e})==35
assert len(rows('逐条件复核'))==22
m=rows('TE规则影响')
assert len(m)==99 and all(int(x['n'])==int(x['removed'])+int(x['remain']) for x in m)
assert all(int(x['removed'])==int(x['head_pass_removed'])+int(x['head_fail_removed']) for x in m)
print('all 159 cases accounted for, frozen files match')
