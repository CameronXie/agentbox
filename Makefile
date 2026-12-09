## help: Display this help message
.PHONY: help
help:
	@echo "Available targets:"
	@grep -E '^## ' $(MAKEFILE_LIST) | sed 's/^## /  /'

## up: Start bootstrap dev container
.PHONY: up
up: create-dev-env
	@echo "Starting bootstrap dev container..."
	@docker compose -f docker-compose.yml up --build -d

## down: Stop bootstrap dev container
.PHONY: down
down:
	@docker compose -f docker-compose.yml down --remove-orphans

## shell: Open a shell in the dev container
.PHONY: shell
shell:
	@docker compose -f docker-compose.yml exec dev bash -l

.PHONY: create-dev-env
create-dev-env:
	@if [ ! -f .env ]; then \
		cp env.example .env; \
		echo "Created .env from env.example"; \
	fi

## install: Symlink cli/agentbox into ~/.local/bin (state seeds on first run)
.PHONY: install
install:
	@bash scripts/install.sh

## uninstall: Remove the ~/.local/bin/agentbox symlink (host state is kept)
.PHONY: uninstall
uninstall:
	@bash scripts/uninstall.sh

## setup: Install dev environment (editable package + dev tools)
.PHONY: setup
setup:
	uv sync

## lint: Syntax-check the shim, then ruff (package + tests) and strict mypy (package)
.PHONY: lint
lint:
	python3 -m py_compile cli/agentbox
	uv run ruff check agentbox tests
	uv run mypy

## test-unit: Run pytest unit tests with coverage report
.PHONY: test-unit
test-unit:
	uv run pytest -q --cov=agentbox --cov-report=term-missing

## test-acceptance-core: Dockerless acceptance (core lifecycle)
.PHONY: test-acceptance-core
test-acceptance-core:
	bash tests/acceptance/acceptance.sh

## test-acceptance-utilities: Dockerless acceptance (utility commands)
.PHONY: test-acceptance-utilities
test-acceptance-utilities:
	bash tests/acceptance/acceptance-utilities.sh

## test-acceptance-docker: Full docker acceptance loop (requires docker)
.PHONY: test-acceptance-docker
test-acceptance-docker:
	bash tests/acceptance/acceptance-docker.sh

## test-acceptance: All acceptance scripts (core + utilities + docker loop)
.PHONY: test-acceptance
test-acceptance: test-acceptance-core test-acceptance-utilities test-acceptance-docker

## test: lint + unit + all acceptance (full gate; requires docker)
.PHONY: test
test: lint test-unit test-acceptance
