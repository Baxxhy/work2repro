#!/usr/bin/env bash
set -euo pipefail
Z=${Z:-.venv/bin/python}
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c 归档校验-12-22.sha256
for f in 生成冻结 求解冻结 管线冻结 交付冻结;do sha256sum --quiet -c "$f-12-22.txt";done
sed -e 's/  diagnose.py$/  诊断初稿-12-22.txt/' -e 's/  check.py$/  核验初稿-12-22.txt/' -e 's/  build.py$/  初始组装-12-22.txt/' -e 's/  test_design.py$/  初始测试-12-22.txt/' 初始管线-12-22.txt | sha256sum --quiet -c -
sed -e 's/  diagnose.py$/  诊断初稿-12-22.txt/' 评分前管线-12-22.txt | sha256sum --quiet -c -
sed -e 's/  diagnose.py$/  诊断初稿-12-22.txt/' -e 's/  check.py$/  核验初稿-12-22.txt/' -e 's/  build.py$/  提取组装-12-22.txt/' 传输管线-12-22.txt | sha256sum --quiet -c -
"$Z" -m unittest -q test_design test_metrics
python3 sample_audit.py | diff - 抽样核验-12-22.txt
"$Z" check.py | diff - 机制核验-12-22.txt
python3 results.py | diff - 统计复算-12-22.txt
"$Z" diagnose.py | diff - 激活统计-12-22.txt
"$Z" changed.py | diff - 改动统计-12-22.txt
"$Z" compare.py | diff - 改动复核-12-22.txt
sha256sum --quiet -c 归档校验-12-22.sha256
