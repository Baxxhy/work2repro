#!/usr/bin/env bash
set -euo pipefail
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
work=$1
derived="$work/offline-images.txt"
closure=$(cat "$work/closure.txt")
closure_id=$(docker image inspect "$closure" --format '{{.Id}}')
closure_alias="swe-milestone-reference/closure:${closure_id:7:16}"
docker image tag "$closure_id" "$closure_alias"
while IFS= read -r image; do
  image_id=$(docker image inspect "$image" --format '{{.Id}}')
  source_alias="swe-milestone-reference/original:${image_id:7:16}"
  target="swe-milestone-reference/with-vendor:${image_id:7:16}-${closure_id:7:16}"
  docker image tag "$image_id" "$source_alias"
  docker build --pull=false --network=none --tag "$target" - > /dev/null <<DOCKER
FROM $closure_alias AS closure
FROM $source_alias
COPY --from=closure /opt/vendor /opt/vendor
LABEL org.opencontainers.image.base.digest="$image_id" org.opencontainers.image.vendor.digest="$closure_id"
DOCKER
  docker image inspect "$target" --format '{{.Id}}'
done < "$work/images.txt" > "$derived"
