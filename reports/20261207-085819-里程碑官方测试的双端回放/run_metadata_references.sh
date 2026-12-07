#!/usr/bin/env bash
set -euo pipefail
work=$1
runner=$(dirname "$0")/run_reference.sh
temporary=$(mktemp)
trap 'rm -f "$temporary"' EXIT
python - "$runner" "$temporary" <<'PY'
import sys
from pathlib import Path
source, destination = map(Path, sys.argv[1:])
text = source.read_text()
before = '''
        tag="$1"
        export LC_ALL=C
'''
after = '''
        case "$1" in
          *-start) tag=b52040b1c2919aabc22c0744777e9e201c623bf3 ;;
          *-end) tag=2f1f79cc7ddaba311bb28a8b1b47dbbcb783294b ;;
          *) exit 2 ;;
        esac
        export LC_ALL=C
'''
assert text.count(before) == 1
text = text.replace(before, after).replace('"$work/offline-runs"', '"$work/metadata-runs"')
text = text.replace('record="$work/offline-runs/', 'record="$work/metadata-runs/')
destination.write_text(text)
PY
bash "$temporary" "$work" 02
