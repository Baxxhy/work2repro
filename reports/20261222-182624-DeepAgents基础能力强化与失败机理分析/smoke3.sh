set -eu
source env.sh
sha256sum deepagents_base/*py deepagents_base/schema.json batch.py suffix.json experiment_config.json manifest.json sample.txt requirements.txt env.sh >freeze.sha256
python -u deepagents_base/main.py fixture3 0067-000 &
python -u deepagents_base/main.py smoke3_B2 $(head -1 sample.txt) 0067-000
wait
