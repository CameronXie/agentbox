#!/usr/bin/env bash
set -eu

repo="$(cd "$(dirname "$0")/.." && pwd)"
bin_dir="${AGENTBOX_BIN_DIR:-$HOME/.local/bin}"
config_home="${AGENTBOX_CONFIG_HOME:-$HOME/.config/agentbox}"

chmod +x "$repo/cli/agentbox"

if ! probe="$("$repo/cli/agentbox" version 2>&1)"; then
  echo "error: agentbox could not start (python >= 3.10 required):" >&2
  printf '%s\n' "$probe" >&2
  exit 1
fi

mkdir -p "$bin_dir" "$config_home"
ln -sf "$repo/cli/agentbox" "$bin_dir/agentbox"

if [ -f "$config_home/env" ]; then
  echo "kept existing $config_home/env"
else
  cp "$repo/env.example" "$config_home/env"
  chmod 600 "$config_home/env"
  echo "seeded $config_home/env — add your API keys, then run: agentbox doctor"
fi

case ":$PATH:" in
  *":$bin_dir:"*) ;;
  *) echo "warning: $bin_dir is not on your PATH — add: export PATH=\"$bin_dir:\$PATH\" to your shell profile" ;;
esac

echo "installed $bin_dir/agentbox (smoke-tested: version $probe)"
