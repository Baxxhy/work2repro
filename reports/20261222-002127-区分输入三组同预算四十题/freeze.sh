#!/usr/bin/env bash
set -euo pipefail
Z=${Z:-.venv/bin/python}
sha256sum --quiet -c 生成冻结-12-22.txt
sha256sum --quiet -c 管线冻结-12-22.txt
"$Z" build.py
"$Z" check.py | tee 机制复算-12-22.txt
sha256sum 冻结测试-12-22.json 输入方案-12-22.json > 交付冻结-12-22.txt
