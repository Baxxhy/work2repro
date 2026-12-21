#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
D=$PWD
G=$(realpath ../../publication/work2repro)
export GIT_SSH_COMMAND='ssh -o Hostname=github.com -p 22 -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=yes -o ServerAliveInterval=10 -o ServerAliveCountMax=3'
python3 -B manifest.py > 归档核验-12-21.txt
mapfile -t names < <(cut -c67- 归档核验-12-21.txt)
names+=(归档核验-12-21.txt)
cd "$G"
test "$(git branch --show-current)" = main
git fetch -q origin main
git merge -q --ff-only origin/main
dest="$G/reports/$(basename "$D")"
mkdir -p "$dest"
cd "$D"; cp --parents -- "${names[@]}" "$dest/"
cd "$dest"
sha256sum --quiet -c 归档核验-12-21.txt
python3 -B verify_snapshot.py >/dev/null
if test -f 配对评分-12-21.json;then python3 -B verify_results.py >/dev/null;fi
git add -- "${names[@]}"
git diff --cached --check -- .
if ! git diff --cached --quiet -- .;then git commit --only -q -m "归档 BlindCourt V2 同预算配对实验 $1" -- "${names[@]}";fi
sha=$(git rev-parse HEAD)
echo "$sha"
git push -q origin HEAD:main
git ls-remote origin refs/heads/main |grep "$sha"
