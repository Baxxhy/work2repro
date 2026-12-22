unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock MSWEA_SILENT_STARTUP=1
export PYTHONPATH="$PWD/.src/mini-swe-agent/src" PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Shanghai B=$PWD/.te
export MSWEA_GLOBAL_CONFIG_DIR="$PWD/.cache/ms"
export PATH="$PWD/.venv/bin:$PATH"
