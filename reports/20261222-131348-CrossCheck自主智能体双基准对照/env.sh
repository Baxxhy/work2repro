unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock B=/root/Baxxhy/work2/benchmarks/testexplora-local PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Shanghai
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker || exit 2
