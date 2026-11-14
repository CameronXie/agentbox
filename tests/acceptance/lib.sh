# Shared acceptance harness: hermetic AGENTBOX_* environment and assertion
# helpers. Sourced by the acceptance*.sh scripts — never executed directly.

acceptance_setup() {
  ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
  AB="$ROOT/cli/agentbox"
  TMP="$(mktemp -d)"
  # agentbox-* names mirror the real dedicated roots — purge refuses to
  # delete state that lives anywhere else
  export AGENTBOX_CONFIG_HOME="$TMP/agentbox-config"
  export AGENTBOX_DATA_HOME="$TMP/agentbox-data"
  export AGENTBOX_STATE_HOME="$TMP/agentbox-state"
  export AGENTBOX_CACHE_HOME="$TMP/agentbox-cache"
  export AGENTBOX_REPO="$ROOT"
  INSTANCES="$AGENTBOX_DATA_HOME/instances"
  ARTIFACTS="$AGENTBOX_DATA_HOME/artifacts"
  PASS=0
  FAIL=0
}

ok() { echo "  ok   $1"; PASS=$((PASS + 1)); }
no() { echo "  FAIL $1"; FAIL=$((FAIL + 1)); }
# checks detach stdin: no check reads it, and an inherited terminal streams
# into docker exec -i
t() { local name="$1"; shift; if "$@" >/dev/null 2>&1 </dev/null; then ok "$name"; else no "$name"; fi; }
tf() { local name="$1"; shift; if "$@" >/dev/null 2>&1 </dev/null; then no "$name"; else ok "$name"; fi; }
tg() { local name="$1" pattern="$2" file="$3"; if grep -qF "$pattern" "$file"; then ok "$name"; else no "$name"; fi; }

acceptance_finish() {
  echo "----------------------------------------"
  echo "passed: $PASS  failed: $FAIL"
  rm -rf "$TMP"
  [ "$FAIL" -eq 0 ]
}
