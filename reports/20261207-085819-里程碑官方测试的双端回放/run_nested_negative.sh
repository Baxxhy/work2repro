#!/usr/bin/env bash
set -euo pipefail
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
work=$1
image=$(sed -n '2p' "$work/offline-images.txt")
endpoint=milestone-milestone_seed_5f5da48_1_sub-02-end
record="$work/offline-runs/02-nested-negative"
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
    file=crates/globset/src/glob.rs
    line=$(grep -nE "^    fn push_alternate\(&mut self\) -> Result<\(\), Error> \{$" "$file" | cut -d: -f1)
    test "$(printf "%s" "$line" | wc -w)" = 1
    sed -i "${line}a\        if !self.alternates_stack.is_empty() { return Err(self.error(ErrorKind::NestedAlternates)); }" "$file"
    test "$("$git_bin" diff --numstat | cut -f1,2)" = "$(printf "1\t0")"
    "$git_bin" diff -- "$file"
    sha256sum Cargo.lock
    report_lock() { sha256sum Cargo.lock; "$git_bin" diff -- Cargo.lock; }
    trap report_lock EXIT
    cargo --config "source.crates-io.replace-with=\"bench-vendor\"" \
      --config "source.bench-vendor.directory=\"/opt/vendor\"" \
      test --workspace --features pcre2 --no-fail-fast -- --test-threads=4
  ' reference "$endpoint" > "$record.log" 2>&1; then
  echo 0 > "$record.exit"
else
  echo "$?" > "$record.exit"
fi
echo "02-nested-negative exit $(cat "$record.exit")"
