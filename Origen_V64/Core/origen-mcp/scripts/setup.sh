#!/bin/sh
# Local setup only. No downloads or client modifications.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
command -v node >/dev/null || { printf '%s\n' 'Node.js 22+ required.' >&2; exit 1; }
node -e 'if(Number(process.versions.node.split(".")[0])<22)process.exit(1)'
CFG=${ORIGEN_CONFIG:-"$HOME/.origen-mcp/config.json"}
if [ ! -e "$CFG" ]; then node "$ROOT/src/cli.mjs" init --config "$CFG"; fi
node "$ROOT/src/cli.mjs" doctor --config "$CFG"
node "$ROOT/src/cli.mjs" client-config generic --config "$CFG"
