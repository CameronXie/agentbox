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

echo "acceptance (docker, full loop)"

mkdir -p "$TMP/pa" "$TMP/pb"
t "setup add a" "$AB" add "$TMP/pa" --name a
t "setup add b" "$AB" add "$TMP/pb" --name b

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

t "18 project registers" "$AB" add "$LAYER_TMP/proj" --name proj
t "18 project instance up" "$AB" up proj
t "18 project skill mounted" "$AB" in proj -- test -f /work/proj/.opencode/skills/proj-skill/SKILL.md
t "18 project command mounted" "$AB" in proj -- test -f /work/proj/.opencode/commands/proj-status.md
t "18 project config is valid json" "$AB" in proj -- jq -e . /work/proj/opencode.json
if "$AB" in proj -- bash -lc 'ls /home/dev/.config/opencode/skills' 2>/dev/null | grep -q adr; then
  ok "18 global skills coexist with project ones"; else no "18 global skills coexist with project ones"; fi
"$AB" destroy proj --force >/dev/null 2>&1
rm -rf "$LAYER_TMP"

echo "derived image + policy verification"

t "19 up --dev adds live mounts" "$AB" up a --dev
if "$AB" in a -- test -d /work/a; then ok "19 --dev instance functional"; else no "19 --dev instance functional"; fi
t "19 dev mounts in override" grep -q "skills:/home/dev/.config/opencode/skills" "$INSTANCES/a/compose.override.yaml"
"$AB" down a >/dev/null 2>&1

t "19 up --port exposes server" "$AB" up a --port 18080
sleep 3
if docker port agentbox-a 2>/dev/null | grep -q "18080"; then
  ok "19 port mapping active"; else no "19 port mapping active"; fi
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
  "$AB" destroy a --force >/dev/null 2>&1
  docker rmi agentbox-nofloor >/dev/null 2>&1
else
  no "19 floor-less image build"
fi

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
docker rmi agentbox-extended >/dev/null 2>&1

acceptance_finish
