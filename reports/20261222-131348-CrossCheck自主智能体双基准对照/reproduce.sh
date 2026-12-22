#!/usr/bin/env bash
# Offline by default. Paid generation only with explicit --generate on original benchmark hosts.
set -euo pipefail
cd "$(dirname "$0")"
sha256sum -c frozen.sha256
if [[ ${1:-} != --generate ]]; then
  python3 verify.py
  exit
fi
source env.sh
mkdir -p .deps
python3 -c 'import six,shutil; shutil.copyfile(six.__file__,".deps/six.py")'
bash prepare.sh
sha256sum -c stage1.sha256
python3 runtime.py
python3 test_agent.py
python3 choose.py
python3 draft.py
python3 confront.py
python3 score.py
python3 shadow.py
python3 export.py
python3 summarize_shadow.py
python3 compare.py
python3 verify.py
