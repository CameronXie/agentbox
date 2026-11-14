#!/usr/bin/env bash
set -euo pipefail

mode="${AGENTBOX_MODE:-task}"
root="${AGENTBOX_WORK_ROOT:-/work}"

if [ -n "${AGENTBOX_PROJECT_URL:-}" ]; then
  name="${AGENTBOX_PROJECT_NAME:-$(basename "${AGENTBOX_PROJECT_URL%.git}")}"
  # the clone source is a bind mount owned by a host uid; its safe.directory
  # exemption rides a throwaway global config — git reads that key from
  # protected config (system/global) only
  safe_cfg="$(mktemp)"
  cat "${GIT_CONFIG_GLOBAL:-$HOME/.gitconfig}" >>"$safe_cfg" 2>/dev/null || true
  printf '\n[safe]\n\tdirectory = *\n' >>"$safe_cfg"
  if [ -n "${AGENTBOX_PROJECT_REF:-}" ]; then
    GIT_CONFIG_GLOBAL="$safe_cfg" git clone --branch "$AGENTBOX_PROJECT_REF" "$AGENTBOX_PROJECT_URL" "$root/$name"
  else
    GIT_CONFIG_GLOBAL="$safe_cfg" git clone "$AGENTBOX_PROJECT_URL" "$root/$name"
  fi
  rm -f "$safe_cfg"
  cd "$root/$name"
fi

case "$mode" in
  task)
    exec opencode run "${AGENTBOX_TASK:?AGENTBOX_TASK is required in task mode}"
    ;;
  serve)
    exec opencode --standalone
    ;;
  shell)
    exec bash -l
    ;;
  *)
    echo "agentbox: unknown AGENTBOX_MODE '$mode' (expected task, serve or shell)" >&2
    exit 1
    ;;
esac
