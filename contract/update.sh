#!/usr/bin/env bash
# Replaces the pinned contract with the one at a commit of mdspark-framework:
#   contract/update.sh COMMIT
set -euo pipefail
commit="${1:?usage: contract/update.sh COMMIT}"
cd "$(dirname "${BASH_SOURCE[0]}")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
git clone -q https://github.com/Ravindu56/mdspark-framework "$work/framework"
git -C "$work/framework" checkout -q "$commit"
source="$work/framework/mdspark-api/contracts/predictor/v1"
rm -rf examples
cp -r "$source/examples" "$source/openapi.yaml" .
sed -i -E "s/at commit \`[0-9a-f]+\`/at commit \`$(git -C "$work/framework" rev-parse --short "$commit")\`/" README.md
