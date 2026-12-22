set -eu
cd "$(dirname "$0")"
old=/root/Baxxhy/work2/diagnostics/20261222-212316-Codex开放源码官方Lite高并发
exec bash launch.sh --resume "$(cat "$old/output/latest_run.txt")" --skip-existing
