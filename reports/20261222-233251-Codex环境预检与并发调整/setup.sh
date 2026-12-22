# 在 4x3090 旧实验目录下执行本脚本，脚本须位于独立归档目录中
export DOCKER_HOST=unix:///run/mutate-docker.sock
set -euo pipefail
assets=$(cd "$(dirname "$0")" && pwd)
unset DOCKER_CONTEXT
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
new=/root/Baxxhy/work2/diagnostics/20261222-233251-Codex环境预检与并发调整
test ! -e "$new/run_open.py"
mkdir -p "$new/bin"
echo '0ba0eb29936b942e281d2745cd0cfff2c7e1eca84c165f01ee2666f238e56399  /tmp/rg-probe-201840/rg'|sha256sum -c -
install -m755 /tmp/rg-probe-201840/rg "$new/bin/rg"
"$new/bin/rg" --version|head -1
cp native_adapter.py launch.sh run_open.py run_recovery.py recover.sh "$new/"
cp recovery/missing.tsv "$new/missing.tsv"
grep '^libercoders/' env_check.log|cut -d' ' -f1 > "$new/images"
cd "$new"
sed -i 's/--n-concurrent 3/--n-concurrent 4/;s@root/recovery/missing.tsv@root/missing.tsv@' recover.sh
sed -i -e 's/"16"/"4"/g' -e "s/'16'/'4'/g" -e '/^native_run = ContainerCollection.run/i import runtime_env\nruntime_env.enable()' run_open.py run_recovery.py

for file in runtime_env.py preflight.py check.sh resume.sh; do
    if [ "$assets" != "$new" ]; then cp "$assets/$file" .; fi
done
sha256sum *.py *.sh bin/rg > deployed.sha256
bash check.sh 2>&1 | tee preflight.log
