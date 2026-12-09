#!/usr/bin/env bash
set -u

source "$(dirname "$0")/lib.sh"
acceptance_setup

echo "acceptance (dockerless, utility commands)"

t "env script syntax" bash -n "$ROOT/scripts/agentbox-env.sh"
t "run script syntax" bash -n "$ROOT/scripts/agentbox-run.sh"

mkdir -p "$TMP/pa"
t "setup add a" "$AB" add "$TMP/pa" --name a
# add stores the physical (realpath) registration; on macOS mktemp returns
# symlinked dirs (/tmp -> /private/tmp), so compare against the resolved path
PA_REAL="$(cd "$TMP/pa" && pwd -P)"

if [ "$("$AB" config get data_home)" = "$AGENTBOX_DATA_HOME" ]; then ok "config get data_home"; else no "config get data_home"; fi
"$AB" config set state_home "$TMP/state2" >/dev/null 2>&1
if [ "$(env -u AGENTBOX_STATE_HOME "$AB" config get state_home)" = "$TMP/state2" ]; then ok "config set persists"; else no "config set persists"; fi
tf "config set rejects config_home" "$AB" config set config_home /x
tf "config set rejects unsafe value" "$AB" config set data_home "/tmp/ev:il"

if [ "$("$AB" path project a)" = "$PA_REAL" ]; then ok "path project"; else no "path project"; fi
if [ "$("$AB" path instance a)" = "$INSTANCES/a" ]; then ok "path instance"; else no "path instance"; fi
if [ "$("$AB" path artifacts a)" = "$AGENTBOX_DATA_HOME/artifacts/a" ]; then ok "path artifacts"; else no "path artifacts"; fi
if [ "$("$AB" path logs)" = "$AGENTBOX_STATE_HOME/logs" ]; then ok "path logs"; else no "path logs"; fi
tf "path project unknown" "$AB" path project ghost

mkdir -p "$ARTIFACTS/a"  # the folder follows the name: the kit writes under artifacts/<project>/
t "rename a c" "$AB" rename a c
if [ -d "$ARTIFACTS/c" ] && [ ! -e "$ARTIFACTS/a" ]; then ok "rename carries artifacts"; else no "rename carries artifacts"; fi
if "$AB" ls --projects | grep -q "^c" >/dev/null 2>&1 && ! "$AB" ls --projects | grep -q "^a "; then ok "rename rewrites registry"; else no "rename rewrites registry"; fi
tf "rename invalid target" "$AB" rename c A
t "rename back" "$AB" rename c a

if "$AB" ls --projects | grep -qF "NAME" && "$AB" ls --projects | grep -qF "$TMP/pa"; then ok "ls --projects lists registry with header"; else no "ls --projects lists registry with header"; fi

CHECK_TMP="$(mktemp -d)"
cp "$ROOT/harness/opencode/floor.json" "$CHECK_TMP/floor.json"
cp "$ROOT/harness/opencode/global.json" "$CHECK_TMP/global.json"
t "permissions regenerates" "$AB" permissions
if cmp -s "$CHECK_TMP/floor.json" "$ROOT/harness/opencode/floor.json" &&
   cmp -s "$CHECK_TMP/global.json" "$ROOT/harness/opencode/global.json"; then
  ok "permissions output stable"; else no "permissions output stable"; fi
rm -rf "$CHECK_TMP"

# Deterministic docker absence on any host: a PATH containing only python3
# (the shim's shebang resolves it via env), so which("docker") fails even
# on docker-equipped dev machines
NOBIN="$(mktemp -d)"
ln -s "$(command -v python3)" "$NOBIN/python3"
if PATH="$NOBIN" "$AB" doctor >/dev/null 2>&1; then no "doctor fails without docker"; else ok "doctor fails without docker"; fi
if PATH="$NOBIN" "$AB" doctor 2>&1 | grep -qF "fail docker binary"; then ok "doctor reports missing docker"; else no "doctor reports missing docker"; fi
rm -rf "$NOBIN"
if "$AB" doctor 2>&1 | grep -qF "ok   repo files"; then ok "doctor checks repo files"; else no "doctor checks repo files"; fi

if "$AB" up a --print-compose 2>/dev/null | grep -qF 'container_name: "agentbox-a"'; then ok "up --print-compose"; else no "up --print-compose"; fi
t "--print-compose writes nothing" test ! -e "$INSTANCES/a"
t "up --dry-run without docker" "$AB" up a --dry-run
t "dry-run wrote override" test -f "$INSTANCES/a/compose.override.yaml"
# a preview renders what a start would use and records nothing; a dry-run records what a start would
if "$AB" up a --port 8080 --print-compose 2>/dev/null | grep -qF '"127.0.0.1:8080:49374"'; then ok "up --port renders localhost mapping"; else no "up --port renders localhost mapping"; fi
t "--print-compose does not record the port" test ! -e "$INSTANCES/a/port"
tf "up --port out of range rejected" "$AB" up a --port 70000 --dry-run
"$AB" up a --port 8080 --dry-run >/dev/null 2>&1
if [ -f "$INSTANCES/a/port" ]; then ok "dry-run records the port"; else no "dry-run records the port"; fi
tf "up --port with --offline rejected" "$AB" up a --port 8080 --offline --dry-run
if "$AB" up a --offline --port 0 --print-compose 2>/dev/null | grep -qF 'network_mode: "none"'; then ok "up --offline"; else no "up --offline"; fi
"$AB" up a --offline --port 0 --dry-run >/dev/null 2>&1
if "$AB" show a 2>/dev/null | grep -qF "network:   none"; then ok "show reports offline posture"; else no "show reports offline posture"; fi
"$AB" up a --no-offline --dry-run >/dev/null 2>&1
t "--no-offline clears recorded flag" test ! -f "$INSTANCES/a/offline"
if "$AB" show a 2>/dev/null | grep -qF "network:   full outbound"; then ok "show reports network posture"; else no "show reports network posture"; fi
"$AB" down a >/dev/null 2>&1
# never started, so nothing was captured: the honest answer is to say so
if "$AB" logs a --last 2>/dev/null | grep -qF "no captured logs"; then ok "logs --last says so before any capture"; else no "logs --last says so before any capture"; fi
if "$AB" show a | grep -qF "image:" && "$AB" show a | grep -qF "projects:"; then
  ok "show prints instance spec"; else no "show prints instance spec"; fi
tf "show unknown instance" "$AB" show ghost

mkdir -p "$INSTANCES/orphan"
if printf 'y\n' | "$AB" clean >/dev/null 2>&1; then ok "clean runs"; else no "clean runs"; fi
t "clean removed orphan" test ! -d "$INSTANCES/orphan"
t "clean kept real instance" test -d "$INSTANCES/a"

tf "logs unknown instance" "$AB" logs ghost
tf "down unknown instance" "$AB" down ghost

# no docker on PATH: destroy cannot know whether a box exists. It says so,
# with the command that removes it, and still clears the instance
NOBIN="$(mktemp -d)"
ln -s "$(command -v python3)" "$NOBIN/python3"
if PATH="$NOBIN" "$AB" destroy a --force 2>&1 | grep -qF "docker rm -f agentbox-a"; then ok "destroy without docker names the box"; else no "destroy without docker names the box"; fi
t "destroy without docker cleared the instance" test ! -e "$INSTANCES/a"

t "purge removes state" "$AB" purge --force
t "config home gone" test ! -e "$AGENTBOX_CONFIG_HOME"
t "data home gone" test ! -e "$AGENTBOX_DATA_HOME"
t "cache home gone" test ! -e "$AGENTBOX_CACHE_HOME"
# and purge --image does not guess why the image stayed
if PATH="$NOBIN" "$AB" purge --force --image 2>&1 | grep -qF "image agentbox:latest was not removed"; then ok "purge --image without docker says so"; else no "purge --image without docker says so"; fi
rm -rf "$NOBIN"

acceptance_finish
