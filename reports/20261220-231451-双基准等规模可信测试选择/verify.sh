#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
python3 evaluate.py | tee 复算记录-12-20.txt
python3 validate.py | tee 实跑核验-12-20.txt
python3 summary.py | tee 项目与证据核验-12-20.txt
python3 audit.py | tee 求解核验-12-20.txt
python3 freeze.py | tee 冻结复核-12-20.txt
python3 funnel.py | tee 组合诊断-12-20.txt
python3 rederive.py | tee 决策重建-12-20.txt
