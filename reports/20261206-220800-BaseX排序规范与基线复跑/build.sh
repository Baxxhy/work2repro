#!/usr/bin/env bash
set -euo pipefail
root=$(realpath "$1")
parent=ce7c6a3499d5f26334ad089d055a416270f86960
historical=e517408edd509bc850dff794975b82a2e814553b
for side in old new; do
  ref=$parent
  if [[ $side == new ]]; then ref=$historical; fi
  mkdir -p "$root/$side/classes"
  tar -xf "$root/$ref.tar.gz" --strip-components=1 -C "$root/$side"
  (
    cd "$root/$side"
    find basex-core/src/main/java -name '*.java' | sort > sources
    javac --release 8 -encoding UTF-8 -d classes @sources
  )
done
