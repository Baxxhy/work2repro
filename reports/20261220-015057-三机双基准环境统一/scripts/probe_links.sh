set -eu
unset DOCKER_CONTEXT
export DOCKER_HOST=unix:///run/mutate-docker.sock
if [ "$(id -un)" = qmx ];then export DOCKER_HOST=unix:///run/user/1006/docker.sock;fi
docker info --format '{{.DockerRootDir}}'
docker network ls --format '{{.Driver}} {{.Name}}'|grep -E '^(bridge bridge|host host|null none)$' || true
for url in 'https://www.w3.org/TR/2006/REC-xml-names-20060816/' 'https://www.google.com/' 'https://www.google.com/image.png' 'https://www.google.com/image2.png' 'http://www.sphinx-doc.org/en/1.4.8/tutorial.html' 'http://www.sphinx-doc.org/en/1.7/intro.html'; do
 (curl -q -s -L --proto '=http,https' --max-redirs 5 --max-time 20 -o /dev/null -w "%{http_code} %{num_redirects} $url\n" "$url" || true) &
done
wait
