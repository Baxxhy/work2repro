#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
Z=${Z:-.venv/bin/python}
sha256sum --quiet -c 归档校验-12-22.sha256
for f in 生成冻结 管线冻结 交付冻结 诊断冻结; do sha256sum --quiet -c "$f-12-22.txt"; done
sed 's/  check.py$/  初次核验-12-22.txt/' 初次冻结-12-22.txt | sha256sum --quiet -c -
"$Z" -m unittest -q test_design test_metrics
"$Z" audit_sample.py | diff - 抽样特判核对-12-22.txt
"$Z" check.py | diff - 机制复算-12-22.txt
python3 results.py | diff - 统计复算-12-22.txt
python3 analysis.py
"$Z" diagnosis.py | diff - 求解复核-12-22.txt
"$Z" grid_summary.py | diff - 全候选统计-12-22.txt
sha256sum --quiet -c 归档校验-12-22.sha256
