#!/bin/bash
set -euo pipefail
python3 preflight.py
cd release
for group in trace-gold trace-mutant;do
    sha256sum -c "$group.submissions"
    test $(find "$group/runs" -name summary.json -path '*/eval_reports/*'|wc -l) -eq 1
done
(cd SpecTrace && sha256sum -c ../freeze.sha256)
python3 ../extract.py
cp ../preflight.csv freeze.sha256 unit.log export/
for group in trace-gold trace-mutant;do
    sed 's|  .*/|  |' "$group.submissions" > "export/$group.submissions"
done
tar czf ../results.tgz -C export .
