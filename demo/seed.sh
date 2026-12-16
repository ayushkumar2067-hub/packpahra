#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
registry=http://127.0.0.1:4873
for file in demo/packages/*.tgz; do
  dir=${file%.tgz}
  spec=$(node -p "const p=require('./$dir/package.json');p.name+'@'+p.version")
  if npm view "$spec" version --registry="$registry" --fetch-retries=0 >/dev/null 2>&1; then continue; fi
  npm publish "$file" --registry="$registry" --ignore-scripts --//127.0.0.1:4873/:_authToken=demo --fetch-retries=0
done
