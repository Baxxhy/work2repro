export W=/root/Baxxhy/work2 TZ=Asia/Shanghai DOCKER_HOST=unix:///run/mutate-docker.sock PYTHONDONTWRITEBYTECODE=1 LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
unset DOCKER_CONTEXT PYTHONPATH
export M=$W/diagnostics/20261222-142212-MiniSWE双基准五组配对 G=$W/benchmarks/SpecGuardBench
export B=$M/.te
source .venv/bin/activate
