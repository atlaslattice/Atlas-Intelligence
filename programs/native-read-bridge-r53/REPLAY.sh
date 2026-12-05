#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m unittest discover -s tests -p 'test_*.py' -q
python3 -O -m unittest discover -s tests -p 'test_*.py' -q
if command -v node >/dev/null; then node --check preview/app.js; fi
python3 src/atlas_bridge.py
printf '%s\n' 'R53 LOCAL/SYNTHETIC ONLY; NO HOST M119 OR NATIVE EFFECT'
