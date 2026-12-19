set -eu
h=$1
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
t=~/miniconda3/envs/tdd/bin/python
s=~/miniconda3/envs/swtbench/bin/python
if [ "$h" = qmx ];then t=~/anaconda3/envs/tddbench/bin/python;s=~/anaconda3/envs/swtbench/bin/python;export DOCKER_HOST=unix:///run/user/1006/docker.sock;fi
if [ "$h" = 4x3090 ];then t=~/Baxxhy/BugReproduce/.venvs/tddbench/bin/python;fi
"$t" -Bu final_tdd.py "$h" pylint-dev__pylint-4661 >final_tdd.log 2>&1 &
tp=$!
"$s" -Bu final_swt.py "$h" >final_swt.log 2>&1 &
sp=$!
wait "$tp"
wait "$sp"
tail -n 2 final_tdd.log
tail -n 2 final_swt.log
