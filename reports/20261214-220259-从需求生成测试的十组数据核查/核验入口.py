from pathlib import Path
import json
from collections import Counter
root=Path(__file__).resolve().parent
a=json.loads((root/'来源与任务-12-14.json').read_text())
assert len(a)==len({r[0] for r in a})==10
assert all(len(r)==6 and all(x.startswith('https://') for x in r[2:4]) for r in a)
counts=Counter(r[4] for r in a)
assert counts=={'程序测试':6,'形式规约测试':1,'操作清单与交互':1,'验收场景':2}
out=['# 从需求生成测试的十组数据',(root/'核验记录-12-14.txt').read_text().strip()]
for name,venue,paper,link,kind,desc in a:
    out.append(f'**[{name}]({link})（[{venue}]({paper})）**。{desc}')
(root/'从需求生成测试的十组数据-12-14.md').write_text('\n\n'.join(out)+'\n')
print(counts)
