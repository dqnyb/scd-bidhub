#!/bin/sh
set -e
cd "$(dirname "$0")"
./auth/run_tests.sh
./loturi/run_tests.sh
./licitare/run_tests.sh
