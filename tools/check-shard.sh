#!/bin/sh
# Kernel-check one instrument's check module on its own. `lake build` already
# checks every module imported from NzLaw.Checked; this script is the
# per-instrument path for a corpus too large to build in one go: it builds the
# modules the check imports (its own data module, the data modules of the
# instruments its external references name and, for a split check module,
# its part modules), then elaborates the check module itself.
# Each import is built by its own `lake build`, one after another: a split
# module's parts are separate processes (AUDIT-4 item 3), and building them
# side by side would add their memory together.
# Usage: sh tools/check-shard.sh Gen/Check/DlmSynHost.lean
set -e
cd "$(dirname "$0")/.."
f="${1:?check module, e.g. Gen/Check/DlmSynHost.lean}"
export PATH="${HOME}/.elan/bin:${PATH}"
lake build NzLaw.Basic
for m in $(sed -En 's/^import (Gen\.[A-Za-z0-9_.]*)$/\1/p' "$f"); do
  lake build "$m"
done
lake env lean "$f"
