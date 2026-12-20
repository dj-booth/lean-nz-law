#!/bin/sh
# Run the Python tests, then build the Lean library (fixture proofs included).
set -e
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -v
if [ -x "$HOME/.elan/bin/lake" ] || command -v lake >/dev/null 2>&1; then
  PATH="$HOME/.elan/bin:$PATH"
  export PATH
  lake build
else
  echo "lake is not on PATH; Python tests passed and the Lean build was skipped." >&2
  exit 1
fi
