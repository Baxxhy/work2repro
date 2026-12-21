set -eu
cd "$(dirname "$0")"
dir=/root/Baxxhy/work2/benchmarks/SpecGuardBench/bc-1221-205933
scp -q -o ClearAllForwardings=yes remote_compat.py 4x3090:"$dir/remote.next"
h=$(sha256sum remote.py|cut -c1-64)
ssh -o ClearAllForwardings=yes 4x3090 "cd $dir && echo '$h  remote.py'|sha256sum -c - && cp remote.py remote_frozen.py && mv remote.next remote.py && sha256sum remote*.py"
