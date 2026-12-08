set -eu
r=$(cd "$(dirname "$0")" && pwd)
cd "$r/.."
export HTTP_PROXY=http://127.0.0.1:31915 HTTPS_PROXY=http://127.0.0.1:31915 ALL_PROXY=http://127.0.0.1:31915
export http_proxy="$HTTP_PROXY" https_proxy="$HTTPS_PROXY" all_proxy="$ALL_PROXY" NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
export HF_HOME="$PWD/.bootstrap/huggingface" PYTHONPATH="$r:$PWD/.bootstrap/FeatureBench:$PWD/SC-align:$PWD" SPEC_INTERFACE_AUDIT="$r/audit" SPEC_INTERFACE_OUT="$r/output"
exec .venv/bin/python "$r/run_hidden.py" --spec-subset data/lite_set.tsv --tag hidden-lite100 "$@"
