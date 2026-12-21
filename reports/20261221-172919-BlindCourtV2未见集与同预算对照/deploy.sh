set -eu
cd "$(dirname "$0")"
remote_dir=/root/Baxxhy/work2/benchmarks/SpecGuardBench/bc-1221-172919
ssh -o ClearAllForwardings=yes 4x3090 "mkdir -p $remote_dir"
scp -q -o ClearAllForwardings=yes sgbase.py remote.py native.py projection.py importer.py 4x3090:"$remote_dir/"
