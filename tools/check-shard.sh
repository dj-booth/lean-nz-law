#!/bin/sh
# Kernel-check one instrument's check module on its own. `lake build` already
# checks every module imported from NzLaw.Checked; this script is the
# per-instrument path for a corpus too large to build in one go: it builds the
# data modules the check imports (its own instrument and the instruments its
# external references name), then elaborates the check module itself.
# Usage: sh tools/check-shard.sh Gen/Check/DlmSynHost.lean
set -e
cd "$(dirname "$0")/.."
f="${1:?check module, e.g. Gen/Check/DlmSynHost.lean}"
export PATH="${HOME}/.elan/bin:${PATH}"
mods=$(sed -En 's/^import (Gen\.[A-Za-z0-9_.]*)$/\1/p' "$f" | tr '\n' ' ')
if [ -n "$mods" ]; then
  # shellcheck disable=SC2086
  lake build NzLaw.Basic $mods
fi
lake env lean "$f"
