"""读取同级既有公开档案，每个任务一行，不接触实现或模型上下文。"""
from collections import Counter
from pathlib import Path
import json, csv, sys

old = Path(__file__).resolve().parent.parent / '20261209-172744-设计一形式化验证门'
cases = json.loads((old/'冒烟配对结果.json').read_text())['cases']
assert len(cases) == len({c['case'] for c in cases}) == 24
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['任务','分组','可编码规则','抽取的检查','完成求解','规约分歧','最终修改'])
stats = Counter()
for c in cases:
    f = json.loads((old/'逐题诊断'/c['case']/'fv_report.json').read_text())
    assert c['checked'] == f['z3_checked_asserts'] == 0
    assert c['encodable'] == f['z3_encodable_rules']
    assert c['before'] == c['after'] and not c['modified'] and not f['modified_flag']
    n = len(f['extracted_assertion_lines'])
    stats.update(lines=n, rules=c['encodable'], divergent=c['divergence'], fp=int(c['before']['fp']))
    out.writerow([c['case'],c['group'],c['encodable'],n,c['checked'],c['divergence'],int(c['modified'])])
assert stats == dict(lines=105,rules=5,divergent=1,fp=19), stats
