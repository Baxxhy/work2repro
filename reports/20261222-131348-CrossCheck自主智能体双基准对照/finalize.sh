#!/usr/bin/env bash
set -euo pipefail
export TZ=Asia/Shanghai
test "$(ls .scores/*.json|wc -l)" -eq 40
python3 export.py
python3 compare.py >summary.log
python3 summarize_shadow.py >shadow-summary.log
python3 report.py >双设计配对实验报告-12-22.md
(
 sha256sum -c frozen.sha256
 sha256sum -c stage{1,2,3}.sha256
 python3 audit_source.py
 python3 test_agent.py
 python3 verify.py
) >核验-12-22.txt 2>&1
