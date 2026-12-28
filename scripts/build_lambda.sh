#!/usr/bin/env bash
# Builds dist/lambda.zip: the app plus its runtime dependencies, compiled for
# AWS Lambda (Python 3.12, arm64 Linux), ready to upload in the Lambda console.
set -euo pipefail

cd "$(dirname "$0")/.."
rm -rf build dist
mkdir -p build/package dist

uv export --no-dev --no-hashes --no-emit-project --quiet -o build/requirements.txt
# Linux ARM wheels: compiled packages such as pydantic-core built on macOS won't run on Lambda.
uv pip install --quiet --target build/package \
  --python-platform aarch64-manylinux2014 --python-version 3.12 --only-binary :all: \
  -r build/requirements.txt
cp -R src/hn_crawler build/package/
find build/package -name "__pycache__" -type d -prune -exec rm -rf {} +

(cd build/package && zip -qr ../../dist/lambda.zip .)
echo "Built dist/lambda.zip ($(du -h dist/lambda.zip | cut -f1))"
