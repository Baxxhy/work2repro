#!/usr/bin/env bash
set -euo pipefail
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
work=$1
shift
mkdir -p "$work/offline-runs"
for stage in "$@"; do
  image=$(sed -n "$((10#$stage))p" "$work/offline-images.txt")
  milestone="milestone_seed_5f5da48_1_sub-$stage"
  max_attempts=60
  for ((attempt=1; attempt<=max_attempts; attempt++)); do
    if timeout 12 docker image inspect "$image" --format '{{.Id}}' 2>/dev/null; then
      break
    fi
    if ((attempt == max_attempts)); then
      echo "Pinned image unavailable for stage $stage" >&2
      exit 1
    fi
    sleep 5
  done
  for endpoint in start end; do
    record="$work/offline-runs/$stage-$endpoint"
    if timeout 480 docker run --rm --pull=never --network=none --cpus=8 --entrypoint /bin/bash \
      -e CARGO_NET_OFFLINE=true -w /testbed "$image" -c '
        set -eu
        git_bin=git
        if test -x /usr/bin/git.real; then git_bin=/usr/bin/git.real; fi
        tag="$1"
        export LC_ALL=C
        "$git_bin" checkout --force "$tag"
        "$git_bin" clean -fd
        printf "REFERENCE_HEAD %s\n" "$("$git_bin" rev-parse HEAD)"
        printf "REFERENCE_TREE %s\n" "$("$git_bin" rev-parse "HEAD^{tree}")"
        printf "REFERENCE_TAG %s\n" "$("$git_bin" rev-parse "$tag^{commit}")"
        test "$("$git_bin" rev-parse HEAD)" = "$("$git_bin" rev-parse "$tag^{commit}")"
        cargo --version
        sha256sum Cargo.lock
        report_lock() { sha256sum Cargo.lock; "$git_bin" diff -- Cargo.lock; }
        trap report_lock EXIT
        cargo --config "source.crates-io.replace-with=\"bench-vendor\"" \
          --config "source.bench-vendor.directory=\"/opt/vendor\"" \
          test --workspace --features pcre2 --no-fail-fast -- --test-threads=4
      ' reference "milestone-$milestone-$endpoint" > "$record.log" 2>&1; then
      echo 0 > "$record.exit"
    else
      echo "$?" > "$record.exit"
    fi
    echo "$stage-$endpoint exit $(cat "$record.exit")"
  done
done
