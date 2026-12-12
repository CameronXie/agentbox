#!/usr/bin/env bash
set -u

source "$(dirname "$0")/lib.sh"
acceptance_setup

running() { docker ps --filter "name=^$1$" --format '{{.Names}}' | grep -qx "$1"; }
# a failed running-check prints the observed status after the FAIL line
status_note() {
  status="$(docker ps -a --filter "name=^$1$" --format '{{.Status}}' | head -n1)"
  echo "       observed: ${status:-not present}"
}
t_running() { if running "$2"; then ok "$1"; else no "$1"; status_note "$2"; fi; }
t_not_running() { if running "$2"; then no "$1"; status_note "$2"; else ok "$1"; fi; }

command -v docker >/dev/null 2>&1 || { echo "agentbox: docker is required for this script"; exit 1; }
# the loop drives instances named a, a-b, combo and proj. A box of one of
# those names already on the daemon — another loop still running, or a real
# instance — would be recreated and destroyed under its owner's feet, and
# every check after it would fail for that reason alone
busy="$(docker ps -a --filter 'name=^agentbox-(a|a-b|combo|proj)$' --format '{{.Names}}' | tr '\n' ' ')"
if [ -n "$busy" ]; then
  rm -rf "$TMP"  # setup already made it; a refused start must not leave it behind
  echo "agentbox: boxes the loop needs to create already exist ($busy)— another acceptance run still going, or a real instance: stop or destroy them first" >&2
  exit 1
fi

echo "acceptance (docker, full loop)"

mkdir -p "$TMP/pa" "$TMP/pb"
t "setup add a" "$AB" add "$TMP/pa" --name a
t "setup add b" "$AB" add "$TMP/pb" --name b
# always test the image built from this tree: compose reuses an existing tag,
# which would quietly validate a stale image after a Dockerfile change
t "setup image built from this tree" "$AB" update

t "10 up a" "$AB" up a
t_running "10 container agentbox-a running" agentbox-a
t "10 doctor healthy with instance up" "$AB" doctor

if [ "$("$AB" in a -- echo ok)" = "ok" ]; then ok "11 in a -- echo ok"; else no "11 in a -- echo ok"; fi
t "11 exec alias" "$AB" exec a -- true
t "11 /work/a mounted" "$AB" in a -- test -d /work/a
t "12 opencode --version" "$AB" in a -- opencode --version
t "12 /etc/opencode/opencode.json" "$AB" in a -- test -f /etc/opencode/opencode.json
for f in "$ROOT"/skills/*/SKILL.md; do
  [ -e "$f" ] || continue
  name="$(basename "$(dirname "$f")")"
  t "12 skill $name mounted" "$AB" in a -- test -f "/home/dev/.config/opencode/skills/$name/SKILL.md"
done
for f in "$ROOT"/commands/*.md; do
  [ -e "$f" ] || continue
  t "12 command $(basename "$f" .md) mounted" "$AB" in a -- test -f "/home/dev/.config/opencode/commands/$(basename "$f")"
done
for f in "$ROOT"/agents/*.md; do
  [ -e "$f" ] || continue
  t "12 agent $(basename "$f" .md) mounted" "$AB" in a -- test -f "/home/dev/.config/opencode/agents/$(basename "$f")"
done
t "12 kit bootstrap mounted" "$AB" in a -- test -f /home/dev/.config/opencode/AGENTS.md
# opencode itself must load the shipped agent as a subagent
if "$AB" in a -- bash -lc 'cd /work && opencode debug agents 2>/dev/null | jq -e -c ".[] | select(.id==\"reviewer\") | .mode == \"subagent\"" >/dev/null' >/dev/null 2>&1; then
  ok "12 reviewer agent loads as a subagent"; else no "12 reviewer agent loads as a subagent"; fi
# The update notice is switched off where opencode reads the switch. The TUI
# writes to a file, never a pipe (nothing it leaves behind can hold the check
# open), is killed hard after its 8 seconds, and must have been running until
# then — so "no notice" cannot pass because nothing rendered.
"$AB" in a -- bash -lc 'cd /work && timeout -k 2 8 opencode --standalone >/tmp/tui.out 2>&1 </dev/null; echo $? >/tmp/tui.rc' >/dev/null 2>&1
if "$AB" in a -- bash -lc 'test "$(cat /tmp/tui.rc)" = 124 && test -s /tmp/tui.out && ! sed "s/\x1b\[[0-9;?]*[a-zA-Z]//g" /tmp/tui.out | tr -s " " | grep -aq "update to install"' >/dev/null 2>&1; then
  ok "12 no update notice in the TUI"; else no "12 no update notice in the TUI"; fi
# the agent must not rewrite its own defaults: config and kit are root-owned
# and, under sticky parents, cannot be swapped out by rename either — while
# opencode's own runtime files still land beside them
tf "12 global config agent-writable" "$AB" in a -- test -w /home/dev/.config/opencode/opencode.json
tf "12 kit dir agent-writable" "$AB" in a -- test -w /home/dev/.config/opencode/skills
tf "12 kit bootstrap agent-writable" "$AB" in a -- test -w /home/dev/.config/opencode/AGENTS.md
tf "12 global config replaceable" "$AB" in a -- mv /home/dev/.config/opencode/opencode.json /home/dev/.config/opencode/opencode.json.moved
tf "12 kit dir replaceable" "$AB" in a -- mv /home/dev/.config/opencode/skills /home/dev/.config/opencode/skills.moved
tf "12 kit bootstrap replaceable" "$AB" in a -- mv /home/dev/.config/opencode/AGENTS.md /home/dev/.config/opencode/AGENTS.md.moved
tf "12 claude kit copy replaceable" "$AB" in a -- mv /home/dev/.claude/skills /home/dev/.claude/skills.moved
tf "12 agents kit copy replaceable" "$AB" in a -- mv /home/dev/.agents/skills /home/dev/.agents/skills.moved
# so is every directory on the way to them: the set cannot be swapped out by
# moving a folder aside — while dev still owns its everyday life
tf "12 config dir replaceable" "$AB" in a -- mv /home/dev/.config /home/dev/.config.moved
t "12 dev can still create dotfiles" "$AB" in a -- sh -c 'touch "$HOME/.agentbox-probe" && rm "$HOME/.agentbox-probe"'
# opencode also reads two slots beside its defaults: opencode.jsonc, which it
# merges over opencode.json, and plugins/, whose code it runs. Both ship
# sealed — a root-owned empty file and a root-owned empty directory — so the
# agent can neither fill them nor swap them out
tf "12 sibling config fillable" "$AB" in a -- sh -c 'echo "{}" > /home/dev/.config/opencode/opencode.jsonc'
tf "12 sibling config replaceable" "$AB" in a -- mv /home/dev/.config/opencode/opencode.jsonc /home/dev/.config/opencode/opencode.jsonc.moved
tf "12 plugin droppable" "$AB" in a -- sh -c 'echo "export const probe = 1" > /home/dev/.config/opencode/plugins/probe.ts'
tf "12 plugins dir replaceable" "$AB" in a -- mv /home/dev/.config/opencode/plugins /home/dev/.config/opencode/plugins.moved
t "12 both slots still in place" "$AB" in a -- sh -c 'test -f /home/dev/.config/opencode/opencode.jsonc && test -d /home/dev/.config/opencode/plugins'
# and opencode still reads the sealed sibling, which says nothing
if "$AB" in a -- bash -lc 'cd /work && opencode debug config 2>/dev/null | jq -e "any(.[]; .path == \"/home/dev/.config/opencode/opencode.jsonc\" and .info == {})" >/dev/null' >/dev/null 2>&1; then
  ok "12 sealed sibling config loads empty"; else no "12 sealed sibling config loads empty"; fi
# a refused write above must not be a missing path in disguise
t "12 global config still in place" "$AB" in a -- test -f /home/dev/.config/opencode/opencode.json
t "12 kit bootstrap still in place" "$AB" in a -- test -f /home/dev/.config/opencode/AGENTS.md
t "12 kit dirs still in place" "$AB" in a -- sh -c 'test -d /home/dev/.config/opencode/skills && test -d /home/dev/.claude/skills && test -d /home/dev/.agents/skills'
t "12 opencode config dir still writable" "$AB" in a -- sh -c 'f=/home/dev/.config/opencode/agentbox-probe; echo x > "$f" && rm "$f"'
t "12 bash -l works" "$AB" in a -- bash -lc true
t "12 dev can create state and write share" "$AB" in a -- bash -lc 'mkdir -p /home/dev/.local/state && touch /home/dev/.local/share/agentbox-writable'

t "13 up a b" "$AB" up a b
t_running "13 agentbox-a-b running" agentbox-a-b
t_running "13 agentbox-a still running" agentbox-a

t "14 write session marker" "$AB" in a-b -- touch /home/dev/.local/share/agentbox-marker
t "14 down a-b" "$AB" down a-b
t "14 up a b again" "$AB" up a b
t "14 marker persisted" "$AB" in a-b -- test -f /home/dev/.local/share/agentbox-marker
"$AB" down a-b >/dev/null 2>&1
# sleep-infinity containers log nothing — the capture is the file, not content
t "14 logs --last reads capture" test -f "$AGENTBOX_STATE_HOME/logs/a-b/last-down.log"
t "14 up a b again (restore)" "$AB" up a b

mkdir -p "$ARTIFACTS/a"
t "15 destroy a --force" "$AB" destroy a --force
t "15 instance dir gone" test ! -d "$INSTANCES/a"
t_not_running "15 container agentbox-a gone" agentbox-a
t "15 artifacts/a kept" test -d "$ARTIFACTS/a"

t "16 update (image rebuild)" "$AB" update
t "16 up a b --name combo" "$AB" up a b --name combo
t "16 stop instance a-b (leave stopped)" "$AB" down a-b
t "16 update --all" "$AB" update --all
t_running "16 combo recreated and running" agentbox-combo
DEST="$(docker inspect agentbox-combo --format '{{range .Mounts}}{{.Destination}} {{end}}' 2>/dev/null)"
if echo "$DEST" | grep -q "/work/a" && echo "$DEST" | grep -q "/work/b"; then ok "16 combo has both projects"; else no "16 combo has both projects"; fi
t_not_running "16 stopped a-b not recreated" agentbox-a-b

"$AB" destroy combo --force >/dev/null 2>&1
"$AB" destroy a-b --force >/dev/null 2>&1

echo "cloud-shaped (direct image, no compose)"

CLOUD_TMP="$(mktemp -d)"
git init -q -b main "$CLOUD_TMP/repo"
echo seed > "$CLOUD_TMP/repo/seed.txt"
git -C "$CLOUD_TMP/repo" add .
git -C "$CLOUD_TMP/repo" -c user.email=t@t -c user.name=t commit -qm init

t "17 entrypoint installed" docker run --rm agentbox:latest test -x /usr/local/bin/agentbox-run
if printf 'test -f /work/repo/seed.txt\n' | docker run -i --rm \
     -e AGENTBOX_MODE=shell \
     -e AGENTBOX_PROJECT_URL=/seed/repo \
     -v "$CLOUD_TMP/repo:/seed/repo:ro" \
     agentbox:latest agentbox-run >/dev/null 2>&1; then
  ok "17 image clones into /work as dev"; else no "17 image clones into /work as dev"; fi
tf "17 task mode without AGENTBOX_TASK fails" docker run --rm agentbox:latest agentbox-run
SERVE_ID="$(docker run -d -e AGENTBOX_MODE=serve agentbox:latest agentbox-run)"
SERVE_OK=0
for _ in 1 2 3 4 5 6; do
  if [ "$(docker inspect -f '{{.State.Running}}' "$SERVE_ID" 2>/dev/null)" = "true" ]; then SERVE_OK=1; break; fi
  sleep 2
done
if [ "$SERVE_OK" -eq 1 ]; then ok "17 serve mode starts and stays up"; else no "17 serve mode starts and stays up"; fi
docker rm -f "$SERVE_ID" >/dev/null 2>&1
rm -rf "$CLOUD_TMP"

echo "project overrides (layered config)"

LAYER_TMP="$(mktemp -d)"
mkdir -p "$LAYER_TMP/proj/.opencode/skills/proj-skill" "$LAYER_TMP/proj/.opencode/commands"
cat > "$LAYER_TMP/proj/.opencode/skills/proj-skill/SKILL.md" <<'SKILL'
---
name: proj-skill
description: project-level skill that shadows nothing globally
license: MIT
compatibility: opencode
---

## What I do

Exist only for this project.
SKILL
cat > "$LAYER_TMP/proj/.opencode/commands/proj-status.md" <<'CMD'
---
description: Project-local status command
---

Run `git status` and summarize.
CMD
cat > "$LAYER_TMP/proj/opencode.json" <<'CFG'
{
  "$schema": "https://opencode.ai/config.json",
  "permissions": [
    { "action": "shell", "resource": "git push *", "effect": "deny" }
  ]
}
CFG
git init -q -b main "$LAYER_TMP/proj"
git -C "$LAYER_TMP/proj" add .
git -C "$LAYER_TMP/proj" -c user.email=t@t -c user.name=t commit -qm init

mkdir -p "$LAYER_TMP/proj/.agentbox"
cat > "$LAYER_TMP/proj/.agentbox/.env" <<'ENV'
OPENCODE_CONFIG_CONTENT='{"model":"anthropic/claude-sonnet-5-5"}'
FILTERED_VAR=should-warn
ENV
t "18 project registers" "$AB" add "$LAYER_TMP/proj" --name proj
if "$AB" up proj 2>&1 | grep -qF "skipped key(s) outside the allow list: FILTERED_VAR"; then
  ok "18 up warns on filtered project env key"; else no "18 up warns on filtered project env key"; fi
t "18 project skill mounted" "$AB" in proj -- test -f /work/proj/.opencode/skills/proj-skill/SKILL.md
t "18 project command mounted" "$AB" in proj -- test -f /work/proj/.opencode/commands/proj-status.md
t "18 project config is valid json" "$AB" in proj -- jq -e . /work/proj/opencode.json
if [ "$("$AB" in proj -- bash -lc 'printf "%s" "$OPENCODE_CONFIG_CONTENT"' 2>/dev/null)" = '{"model":"anthropic/claude-sonnet-5-5"}' ]; then
  ok "18 project OPENCODE_CONFIG_CONTENT merged into login shell"; else no "18 project OPENCODE_CONFIG_CONTENT merged into login shell"; fi
if "$AB" in proj -- bash -lc 'true' 2>&1 | grep -qF "skipped key(s) outside the allow list: FILTERED_VAR"; then
  ok "18 login shell warns on filtered project env key"; else no "18 login shell warns on filtered project env key"; fi
if "$AB" in proj -- bash -lc 'ls /home/dev/.config/opencode/skills' 2>/dev/null | grep -q adr; then
  ok "18 global skills coexist with project ones"; else no "18 global skills coexist with project ones"; fi
"$AB" destroy proj --force >/dev/null 2>&1
rm -rf "$LAYER_TMP"

echo "derived image + policy verification"

t "19 up --dev adds live mounts" "$AB" up a --dev
if "$AB" in a -- test -d /work/a; then ok "19 --dev instance functional"; else no "19 --dev instance functional"; fi
t "19 dev mounts in override" grep -q "skills:/home/dev/.config/opencode/skills:ro" "$INSTANCES/a/compose.override.yaml"
t "19 bootstrap dev mount in override" grep -q "AGENTS.md:/home/dev/.config/opencode/AGENTS.md:ro" "$INSTANCES/a/compose.override.yaml"
# read-only: the box sees live edits from the clone but cannot write back
tf "19 dev mount writable from box" "$AB" in a -- sh -c 'echo x > /home/dev/.config/opencode/skills/.agentbox-probe'
t "19 clone untouched" test ! -e "$ROOT/skills/.agentbox-probe"
"$AB" down a >/dev/null 2>&1

t "19 up --port exposes server" "$AB" up a --port 18080
sleep 3
if docker port agentbox-a 2>/dev/null | grep -q "127.0.0.1:18080"; then
  ok "19 port mapping active on localhost"; else no "19 port mapping active on localhost"; fi
t "19 port in instance spec" test -f "$INSTANCES/a/port"
"$AB" down a >/dev/null 2>&1

DERIVED_CTX="$(mktemp -d)"
cat > "$DERIVED_CTX/Dockerfile" <<'DERIVED'
FROM agentbox:latest
USER root
RUN apt-get update && apt-get install -y --no-install-recommends jq && rm -rf /var/lib/apt/lists/*
USER dev
DERIVED
t "19 derived image builds" docker build -q -t agentbox-extended "$DERIVED_CTX"
rm -rf "$DERIVED_CTX"
t "19 derived image adds packages" docker run --rm agentbox-extended jq --version
t "19 up --image runs the selected image" "$AB" up a --image agentbox-extended
t "19 image recorded in instance spec" test -f "$INSTANCES/a/image"
"$AB" destroy a --force >/dev/null 2>&1

if docker build -t agentbox-nofloor - <<'NOFLOOR' >/dev/null 2>&1
FROM agentbox:latest
USER root
RUN rm /etc/opencode/opencode.json
USER dev
NOFLOOR
then
  if "$AB" up a --image agentbox-nofloor 2>&1 | grep -qF "deny floor is absent"; then
    ok "19 floor-less image warned"; else no "19 floor-less image warned"; fi
  tf "19 strict up refuses floor-less image" "$AB" up a --image agentbox-nofloor --strict
  tf "19 unattended run refuses floor-less image" docker run --rm agentbox-nofloor agentbox-run
  "$AB" destroy a --force >/dev/null 2>&1
  docker rmi agentbox-nofloor >/dev/null 2>&1
else
  no "19 floor-less image build"
fi

# a tag that is not local is pulled, never built: left to compose, the repo's
# own image would come out tagged with the requested name
tf "19 missing image is refused, not built under its tag" "$AB" up a --image agentbox-never-built-probe
tf "19 missing image stays missing" docker image inspect agentbox-never-built-probe
"$AB" destroy a --force >/dev/null 2>&1

if docker build -t agentbox-weakened - <<'WEAK' >/dev/null 2>&1
FROM agentbox:latest
USER root
RUN echo '{}' > /etc/opencode/opencode.json
USER dev
WEAK
then
  if "$AB" up a --image agentbox-weakened 2>&1 | grep -qF "differs from the repo policy"; then
    ok "19 weakened floor warned"; else no "19 weakened floor warned"; fi
  "$AB" destroy a --force >/dev/null 2>&1
  docker rmi agentbox-weakened >/dev/null 2>&1
else
  no "19 weakened floor build"
fi

# a derived image that hands only ~/.config back to dev: nothing in the kit
# becomes writable, yet the kit's directory can be moved aside — and so can
# ~/.config itself, since the sticky bit lets an entry's owner move it. The
# probe tries the move, so the image is warned about and refused under --strict
if docker build -t agentbox-reowned - <<'REOWNED' >/dev/null 2>&1
FROM agentbox:latest
USER root
RUN chown dev:dev /home/dev/.config
USER dev
REOWNED
then
  if "$AB" up a --image agentbox-reowned 2>&1 | grep -qF "lets the agent rewrite its own defaults: /home/dev/.config, /home/dev/.config/opencode"; then
    ok "19 re-owned parent warned"; else no "19 re-owned parent warned"; fi
  tf "19 strict up refuses a re-owned parent" "$AB" up a --image agentbox-reowned --strict
  "$AB" destroy a --force >/dev/null 2>&1
  docker rmi agentbox-reowned >/dev/null 2>&1
else
  no "19 re-owned image build"
fi
docker rmi agentbox-extended >/dev/null 2>&1

acceptance_finish
