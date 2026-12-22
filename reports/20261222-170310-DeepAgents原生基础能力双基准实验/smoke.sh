source env.sh
python -u deepagents_base/main.py "$1" $(python -c 'import json;print(" ".join(json.load(open("experiment_config.json"))["smoke"]))')
