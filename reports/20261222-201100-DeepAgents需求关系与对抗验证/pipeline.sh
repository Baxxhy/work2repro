set -eu
source env.sh
until [ "$(find .probes/Seed_B1 -name result.json 2>/dev/null|wc -l)" = 40 ];do sleep 5;done
sha256sum -c method.sha256 >freeze.log
sha256sum .runs/Seed_B1/*/final.py .reader/*/law.py .probes/Seed_B1/*/result.json >inputs.sha256
python -u batch.py >batch.log 2>&1
sha256sum -c inputs.sha256 >verified.log
python -u scoring.py >scoring.log 2>&1
python summary.py >summary.log 2>&1
for phase in Full D2 D1 Review;do python -u probe.py "$phase" > "$phase.log" 2>&1;done
