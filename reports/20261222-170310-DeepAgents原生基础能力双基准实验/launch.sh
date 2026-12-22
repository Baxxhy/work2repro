set -eu
source env.sh
sha256sum --check freeze.sha256 >verify.log
python -u deepagents_base/main.py formal > generation.log 2>&1
python -u deepagents_base/grade.py formal > evaluation.log 2>&1
