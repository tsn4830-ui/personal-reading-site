#!/usr/bin/env sh
set -eu

cd "$(dirname "$0")/.."
python3 tools/configure.py
python3 tools/fetch_papers.py
python3 tools/export_ris.py --only-interesting
