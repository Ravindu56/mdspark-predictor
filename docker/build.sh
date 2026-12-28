#!/usr/bin/env bash
# Builds the image from the current commit and prints its tag last. ALLOW_DIRTY=1 permits
# uncommitted changes and marks the tag.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
revision="$(git rev-parse --short=12 HEAD)"
if [ -n "$(git status --porcelain)" ]; then
  [ "${ALLOW_DIRTY:-}" = 1 ] || { echo "commit your changes first" >&2; exit 1; }
  revision="$revision-dirty"
fi
docker build --build-arg "REVISION=$revision" \
  -t "ghcr.io/ravindu56/mdspark-predictor:$revision" -f docker/Dockerfile . >&2
echo "$revision"
