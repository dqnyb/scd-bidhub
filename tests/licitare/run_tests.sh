#!/bin/sh
set -e
cd "$(dirname "$0")"
npx --yes newman run licitare.postman_collection.json --env-var "base_url=${BASE_URL:-http://localhost}"
BASE_URL="${BASE_URL:-http://localhost}" python3 oferte_simultane.py
