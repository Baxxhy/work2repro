#!/usr/bin/env bash
set -euo pipefail
Z=${Z:-.venv/bin/python}
for f in 生成冻结 求解冻结 公开输入摘要 管线冻结;do sha256sum --quiet -c "$f-12-22.txt";done
python3 build.py
"$Z" check.py |tee 机制核验-12-22.txt
sha256sum 输入方案-12-22.json 冻结测试-12-22.json > 交付冻结-12-22.txt
