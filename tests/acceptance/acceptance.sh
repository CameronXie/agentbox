#!/usr/bin/env bash
set -u

source "$(dirname "$0")/lib.sh"
acceptance_setup

echo "acceptance (dockerless, core lifecycle)"

t "1 py_compile" python3 -m py_compile "$AB"
if [ "$("$AB" version)" = "$("$AB" --version)" ]; then ok "1 --version flag matches version"; else no "1 --version flag matches version"; fi
t "1 help" "$AB" help

mkdir -p "$TMP/pa"
t "2 add a" "$AB" add "$TMP/pa" --name a
if "$AB" ls --projects | grep -qF "a" >/dev/null 2>&1 && "$AB" ls --projects | grep -qF "$TMP/pa"; then ok "2 ls --projects shows a"; else no "2 ls --projects shows a"; fi
tf "2 duplicate add fails" "$AB" add "$TMP/pa" --name a
tf "2 invalid name A" "$AB" add "$TMP/pa" --name A
tf "2 invalid name a-" "$AB" add "$TMP/pa" --name "a-"
LONG="$(printf 'a%.0s' $(seq 1 64))"
tf "2 invalid name 64 chars" "$AB" add "$TMP/pa" --name "$LONG"

mkdir -p "$TMP/with space"
if "$AB" add "$TMP/with space" --name sp 2>&1 | grep -q warning; then ok "3 space path warns"; else no "3 space path warns"; fi
t "3 space path registers" "$AB" add "$TMP/with space" --name sp2
mkdir -p "$TMP/co:lon"
tf "3 colon path rejected" "$AB" add "$TMP/co:lon"
mkdir -p "$TMP/qu\"ote"
tf "3 quote path rejected" "$AB" add "$TMP/qu\"ote"

# the exit code depends on docker presence (compose up may fail on a
# dockerless host) — the written override is the dockerless contract and is
# asserted below
"$AB" up a >/dev/null 2>&1
OVR="$INSTANCES/a/compose.override.yaml"
t "4 override written" test -f "$OVR"
tg "4 container_name" 'container_name: "agentbox-a"' "$OVR"
tg "4 hostname" 'hostname: "a"' "$OVR"
tg "4 env_file global" "env_file:" "$OVR"
tg "4 env_file .env entry" ".env" "$OVR"
tg "4 /work/a mount" ":/work/a" "$OVR"
tg "4 artifacts mount" ":/agentbox/artifacts" "$OVR"
tg "4 data mount" ":/home/dev/.local/share" "$OVR"
tg "4 projects meta" "a" "$INSTANCES/a/projects"
t "4 .env touched" test -f "$INSTANCES/a/.env"

rm -rf "$TMP/pa"
tf "5 up fails on missing path" "$AB" up a
if "$AB" up a 2>&1 | grep -qF "path no longer exists"; then ok "5 exact missing-path message"; else no "5 exact missing-path message"; fi
if "$AB" ls --projects | grep -qF "[missing]"; then ok "5 ls marks missing"; else no "5 ls marks missing"; fi
t "5 destroy a --force" "$AB" destroy a --force
t "5 rm a after instance gone" "$AB" rm a

tf "6 up unknown project" "$AB" up missing
if "$AB" up missing 2>&1 | grep -qF "agentbox add"; then ok "6 hints agentbox add"; else no "6 hints agentbox add"; fi

mkdir -p "$TMP/pa"
t "7 re-add a" "$AB" add "$TMP/pa" --name a
mkdir -p "$ARTIFACTS/a"
if printf 'y\n' | "$AB" rm a --artifacts >/dev/null 2>&1; then ok "7 rm --artifacts y"; else no "7 rm --artifacts y"; fi
t "7 artifacts deleted" test ! -d "$ARTIFACTS/a"

t "8 add x" "$AB" add "$TMP/pa" --name x
mkdir -p "$INSTANCES/x"
tf "8 rm x ambiguous" "$AB" rm x
if "$AB" rm x 2>&1 | grep -qF "ambiguous"; then ok "8 ambiguity message"; else no "8 ambiguity message"; fi
rmdir "$INSTANCES/x"
t "8 cleanup rm x" "$AB" rm x

mkdir -p "$INSTANCES/keep"
if printf 'n\n' | "$AB" destroy keep >/dev/null 2>&1; then ok "9 destroy n accepted"; else no "9 destroy n accepted"; fi
t "9 nothing deleted" test -d "$INSTANCES/keep"

acceptance_finish
