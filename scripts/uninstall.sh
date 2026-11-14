#!/usr/bin/env bash
set -eu

bin_dir="${AGENTBOX_BIN_DIR:-$HOME/.local/bin}"

rm -f "$bin_dir/agentbox"
echo "removed $bin_dir/agentbox — host state untouched (run 'agentbox purge' to remove it)"
