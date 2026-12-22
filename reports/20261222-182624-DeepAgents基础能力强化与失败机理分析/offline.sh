set -eu
source env.sh
until test -f delivery.sha256 && test "$(wc -l <delivery.sha256)" = 480;do sleep 12;done
sha256sum --quiet -c delivery.sha256
python -u examples.py >examples.log 2>&1 &
until test "$(find .scores/B? -maxdepth 1 -name '*.json' 2>/dev/null|wc -l)" = 120;do sleep 12;done
python -u oracle.py >oracle.log 2>&1 &
python -u observe.py >observe.log 2>&1 &
python -u report.py >report.log 2>&1
wait
