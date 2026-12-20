#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
python3 score.py | tee 双基准核验-12-21.txt
python3 audit.py | tee 模型核对-12-21.txt
python3 locate.py | tee 失败行核验-12-21.txt
python3 evidence.py | tee 证据核验-12-21.txt
python3 controls.py | tee 阳性核验-12-21.txt
python3 -c 'from pathlib import Path;[compile(p.read_text(),p.name,"exec") for p in Path(".").glob("*.py")]'
