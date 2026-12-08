#!/bin/sh
set -e
cd "$(dirname "$0")"
npx --yes newman run loturi.postman_collection.json --env-var "base_url=${BASE_URL:-http://localhost}"
