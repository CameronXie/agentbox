FROM node:22-bookworm-slim

ARG OPENCODE_VERSION=latest

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       bash build-essential pkg-config \
       git curl wget ripgrep jq less procps openssh-client ca-certificates \
       python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @opencode/cli@${OPENCODE_VERSION} \
    && npm cache clean --force

RUN useradd -m -s /bin/bash dev \
    && mkdir -p /etc/opencode \
       /home/dev/.config/opencode/agents \
       /home/dev/.config/opencode/commands \
       /home/dev/.claude/skills \
       /home/dev/.agents/skills \
    && chown -R dev:dev /home/dev

RUN mkdir -p /work /home/dev/.local/share /home/dev/.local/state /home/dev/.cache \
    && chown -R dev:dev /work /home/dev/.local /home/dev/.cache

COPY harness/opencode/floor.json /etc/opencode/opencode.json
COPY scripts/agentbox-env.sh /etc/profile.d/agentbox-env.sh
COPY scripts/agentbox-run.sh /usr/local/bin/agentbox-run
# classic-builder compatible (COPY --chmod needs BuildKit, which the nested
# dev daemon does not guarantee)
RUN chmod 0755 /usr/local/bin/agentbox-run
COPY --chown=dev:dev harness/opencode/global.json /home/dev/.config/opencode/opencode.json
COPY --chown=dev:dev skills/ /home/dev/.config/opencode/skills/
COPY --chown=dev:dev skills/ /home/dev/.claude/skills/
COPY --chown=dev:dev skills/ /home/dev/.agents/skills/
COPY --chown=dev:dev agents/ /home/dev/.config/opencode/agents/
COPY --chown=dev:dev commands/ /home/dev/.config/opencode/commands/

USER dev
ENV HOME=/home/dev
WORKDIR /work
EXPOSE 49374
CMD ["sleep", "infinity"]
