#!/bin/bash
set -euo pipefail
dir="$(cd "$(dirname "$0")" && pwd)"
source_dir="$(realpath "${1:-$dir/../20261220-154728-双基准失败对照}")"
tmp="$(mktemp -d)"
cd "$tmp"
cp "$dir/函数分组-12-20.csv" .
python3 "$dir/counterfactual.py" "$source_dir" |diff - "$dir/复算记录-12-20.txt"
python3 "$dir/order.py" "$source_dir" |diff - "$dir/顺序复核-12-20.txt"
python3 "$dir/family.py" "$source_dir" |diff - "$dir/函数复核-12-20.txt"
python3 "$dir/cluster.py" "$source_dir" |diff - "$dir/共同失败统计-12-20.txt"
for f in 保留数量对照 逐任务子集期望 仓库敏感性 跨仓库顺序复核 按函数对照 共同失败复核;do
 cmp "$f-12-20.csv" "$dir/$f-12-20.csv"
 echo "$f OK"
done
cd "$dir"
python3 - <<'PY'
from pathlib import Path
import json
def read(n):return json.loads(Path(n+'-12-20.json').read_text())
v=read('协作核验')
assert v['ok'] and not v['errors'] and v['verification_status']=='partial'
assert {x['idea_id'] for x in read('InsightPro候选卡片') if x['version']==2}=={'atlas','suite'}
assert len(read('同行评审与修订'))==5
assert [e['idea_id'] for e in read('独立排序')['selected']]==['atlas','suite']
print('2 cards, 5 review records, strict validation with retrieval warnings OK')
PY
