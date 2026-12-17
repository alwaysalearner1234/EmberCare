#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
sam build
sam deploy --no-confirm-changeset --no-fail-on-empty-changeset
echo "P0 backend deployed cleanly. Tag freeze ready: git tag p0-freeze-v1"
