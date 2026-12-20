set -eu
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
test "$(docker info --format '{{.DockerRootDir}}')" = /root/lby-docker
img=libercoders/featurebench-specs_scikit_learn-instance_d734ea34
if ! docker image inspect "$img" >/dev/null 2>&1; then
 docker pull "$img@sha256:a9bd4207ee63bfdc8e96f99b0867c6248c3bf2700fdc4deb2442d316ce6a3ade"
 docker tag "$img@sha256:a9bd4207ee63bfdc8e96f99b0867c6248c3bf2700fdc4deb2442d316ce6a3ade" "$img"
fi
docker image inspect "$img" --format '{{.Id}}'
