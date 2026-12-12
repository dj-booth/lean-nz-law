#!/bin/sh
# Kernel-check one shard. `lake build` already checks shards imported from
# NzLaw.Checked. This script is the full-corpus path: a later shard that is
# too large to import from the root is checked on its own.
# Usage: sh tools/check-shard.sh Gen/Shard0.lean
set -e
cd "$(dirname "$0")/.."
f="${1:?shard file}"
export PATH="${HOME}/.elan/bin:${PATH}"
mods=$(sed -En 's/^import (Gen\.[A-Za-z0-9_.]*)$/\1/p' "$f" | tr '\n' ' ')
if [ -n "$mods" ]; then
  # shellcheck disable=SC2086
  lake build $mods
fi
lake env lean "$f"
