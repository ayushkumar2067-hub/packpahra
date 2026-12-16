#!/bin/bash
set -eu
# Supply directories containing installed npm dependencies.
docker compose run --rm --no-deps -v "$PWD/verdict/app:/app/app:ro" -v "$PWD:/work" -v "$1:/deps/node_modules:ro" -v "$2:/npm/node_modules:ro" verdict sh -c 'cd /work && export PYTHONPATH=/app PACKPAHRA_DATASET=ml/dataset.json && python -m ml.build_dataset /deps /npm && python -m ml.train && python -m ml.evaluate > docs/EVALUATION.md'
