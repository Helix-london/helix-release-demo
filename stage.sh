#!/usr/bin/env bash
set -euo pipefail
# Registry exists only on the disposable runner.
docker run -d --name registry -p 127.0.0.1:5000:5000 registry:3@sha256:29172d09b5bc18e830ee72cb587f969766f6305b479daacab52575e1bbc27469
build() {
  local tag="localhost:5000/helix:$1"
  docker build --label "org.opencontainers.image.revision=$GITHUB_SHA" -t "$tag" "$2" >&2
  docker push "$tag" >&2
  docker image inspect --format '{{index .RepoDigests 0}}' "$tag"
}
GOOD=$(build approved .)
# Isolate a deliberately faulty image fixture from the application source.
fixture=$(mktemp -d)
cp service.py Dockerfile "$fixture/"
sed -i 's/and all(site/and any(site/' "$fixture/service.py"
BAD=$(build candidate "$fixture")
export GOOD BAD
python3 drill.py
