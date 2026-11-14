FROM python:3.14-slim

# iptables is a dockerd dependency, not a dev convenience: the bridge driver
# refuses to start without it (nested builds then have no NAT → no network)
RUN set -eux \
    && apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      git \
      iptables \
      jq \
      less \
      make \
      tree \
      unzip \
      vim \
      zip \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ARG UV_VERSION=0.12.17

ENV PATH="/root/.opencode/bin:/root/.local/bin:$PATH"

WORKDIR /tmp

ARG OPENCODE_VERSION=2.2.7

RUN set -eux \
    # Install OpenCode v2 - pinned like every other tool below; PATH is set
    # via ENV, so the installer must not touch shell config files
    && curl -fsSL https://opencode.ai/v2/install | bash -s -- --version "${OPENCODE_VERSION}" --no-modify-path \
    && opencode --version \
    # Install uv
    && curl -LsSf "https://astral.sh/uv/${UV_VERSION}/install.sh" | sh \
    && uv --version \
    && rm -rf /tmp/*

# Docker engine + CLI (static) and the compose plugin, so the full docker
# acceptance loop runs inside the dev container
ARG DOCKER_VERSION=29.9.3
ARG COMPOSE_VERSION=5.7.1

RUN set -eux \
    && curl -fsSL "https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_VERSION}.tgz" -o docker.tgz \
    && tar -xzf docker.tgz \
    && mv docker/* /usr/local/bin/ \
    && rm -rf docker docker.tgz \
    && mkdir -p /usr/local/lib/docker/cli-plugins \
    && curl -fsSL "https://github.com/docker/compose/releases/download/v${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
       -o /usr/local/lib/docker/cli-plugins/docker-compose \
    && chmod +x /usr/local/lib/docker/cli-plugins/docker-compose \
    && docker --version \
    && dockerd --version \
    && docker compose version
