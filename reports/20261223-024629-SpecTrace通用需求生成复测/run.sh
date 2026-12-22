#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export TZ=Asia/Shanghai DOCKER_HOST=unix:///run/mutate-docker.sock
unset DOCKER_CONTEXT SPECTRACE_BASE SPECTRACE_DIAGNOSIS
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
both(){
    local ref pid status=0
    local -a pids=()
    for ref in gold mutant;do
        JOBS="${JOBS:-3}" bash SpecTrace/launch.sh trace "$ref" "$@" > "trace-$ref.$1.log" 2>&1 &
        pids+=("$!")
    done
    for pid in "${pids[@]}";do wait "$pid" || status=1;done
    return "$status"
}
trap 'echo "Stopped at line $LINENO" >&2' ERR
(cd SpecTrace && sha256sum -c ../freeze.sha256)
date
both 1 2
prior=${SPECTRACE_FINISH:-${SPECTRACE_PILOT:-}}
if [[ -n $prior ]];then
    # Do not start scoring while either original generation process is still active.
    while read -r pid;do
        while [[ -r /proc/$pid/cmdline ]] && grep -aFq "/SpecTrace/official.py" "/proc/$pid/cmdline";do sleep 10;done
    done < "$prior/generation.pids"
    unset SPECTRACE_PILOT SPECTRACE_FINISH
fi
(cd SpecTrace && sha256sum -c ../freeze.sha256)
python3 freeze.py |tee frozen.txt
JOBS=4 both 3 4 5
sha256sum -c trace-gold.submissions trace-mutant.submissions > checked.txt
python3 extract.py
test "$(wc -l < export/tasks.csv)" -eq 21
echo "Official results exported"
date
