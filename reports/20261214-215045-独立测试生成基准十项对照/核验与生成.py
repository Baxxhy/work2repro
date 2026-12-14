from pathlib import Path
import json
root=Path(__file__).resolve().parent
rows=json.loads((root/'来源及口径-12-14.json').read_text())
assert len(rows)==len({x[0] for x in rows})==10
assert all(len(x)==5 and all(link.startswith('https://') for link in x[2:4]) for x in rows)
assert sum('2026' in x[1] and 'CCF' in x[1] for x in rows)==3
assert sum('arXiv 2026' in x[1] for x in rows)==6
assert rows[-1][1]=='ACL 2025 短论文，CCF A'
lines=['# 十个以测试生成或验证为主要任务的独立基准',(root/'核验记录-12-14.txt').read_text().strip()]
for name,venue,paper,data,body in rows:
    lines.append(f'**[{name}]({data})（[{venue}]({paper})）**。{body}')
(root/'独立测试生成基准十项对照-12-14.md').write_text('\n\n'.join(lines)+'\n')
print('已核对 10 个独立基准，3 个 2026 会议、6 个 2026 预印本、1 个 2025 会议。')
