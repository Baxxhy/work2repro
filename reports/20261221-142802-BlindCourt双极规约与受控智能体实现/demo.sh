set -eu
cd "$(dirname "$0")"
mkdir -p .blank
export PYTHONPATH="$PWD/src"
exec "$1" -B -m blindcourt.cli --spec-json 接口示例-12-21.json --mode blackbox --model gpt-6-luna --repo-cwd .blank --runtime-image sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6 --out-dir "$2"
