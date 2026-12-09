FROM node:22-bookworm-slim

ARG OPENCODE_VERSION=2.2.7

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       bash build-essential pkg-config \
       git curl wget ripgrep jq less procps openssh-client ca-certificates \
       python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @opencode/cli@${OPENCODE_VERSION} \
    && npm cache clean --force

RUN useradd -m -s /bin/bash dev \
    && mkdir -p /etc/opencode /home/dev/.config/opencode /home/dev/.claude /home/dev/.agents \
    && chown -R dev:dev /home/dev

RUN mkdir -p /work /home/dev/.local/share /home/dev/.local/state /home/dev/.cache \
    && chown -R dev:dev /work /home/dev/.local /home/dev/.cache

# The agent must not be able to rewrite its own defaults: the config and kit
# copied below are root-owned, and so is every directory on the way to them —
# dev cannot move one aside and put its own in place. The directories stay
# writable, since opencode writes service.json beside its config, and carry
# the sticky bit: dev can add an entry and never replace or remove a
# root-owned one. A command that can edit these files can grant itself
# permission: https://code.claude.com/docs/en/sandboxing#protected-paths
# plugins/ is the exception: nothing may be added there, so it stays root's alone
RUN mkdir -p /home/dev/.config/opencode/plugins \
    && chown root:root /home/dev /home/dev/.config \
        /home/dev/.config/opencode /home/dev/.config/opencode/plugins \
        /home/dev/.claude /home/dev/.agents \
    && chmod 1777 /home/dev /home/dev/.config \
        /home/dev/.config/opencode /home/dev/.claude /home/dev/.agents

COPY harness/opencode/floor.json /etc/opencode/opencode.json
COPY scripts/agentbox-env.sh /etc/profile.d/agentbox-env.sh
COPY scripts/agentbox-run.sh /usr/local/bin/agentbox-run
# classic-builder compatible (COPY --chmod needs BuildKit, which the nested
# dev daemon does not guarantee)
RUN chmod 0755 /usr/local/bin/agentbox-run
COPY harness/opencode/global.json /home/dev/.config/opencode/opencode.json
# opencode merges opencode.jsonc over opencode.json and runs the plugins it
# finds beside them: the one ships as a root-owned empty file, the other as a
# root-owned empty directory, so no file of the agent's can speak over the
# defaults
COPY harness/opencode/sibling.jsonc /home/dev/.config/opencode/opencode.jsonc
COPY harness/opencode/AGENTS.md /home/dev/.config/opencode/AGENTS.md
COPY skills/ /home/dev/.config/opencode/skills/
COPY skills/ /home/dev/.claude/skills/
COPY skills/ /home/dev/.agents/skills/
COPY agents/ /home/dev/.config/opencode/agents/
COPY commands/ /home/dev/.config/opencode/commands/

USER dev
ENV HOME=/home/dev
WORKDIR /work
EXPOSE 49374
CMD ["sleep", "infinity"]
