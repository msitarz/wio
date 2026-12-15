# Thin entry points. The checks themselves are defined in prek.toml (hooks) and
# pyproject.toml (tool settings), so local runs and CI use the same commands.

.DEFAULT_GOAL := help
.PHONY: help install lint changed test check build slow audit secrets clean

help: ## Show this help
	@awk 'BEGIN {FS = ":.*## "} /^[a-z-]+:.*## / {printf "  %-8s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# A linked worktree gets its own hooks directory through a per-worktree
# core.hooksPath, so installing there never rewrites the hooks of another
# worktree, which would point at the venv of the worktree that ran it last.
# Only enable extensions.worktreeConfig when not already set so worktree
# installs do not touch the shared .git/config file.
install: ## Sync the environment and install the git hooks
	uv sync --locked
	@if [ "$$(git rev-parse --absolute-git-dir)" != "$$(git rev-parse --path-format=absolute --git-common-dir)" ]; then \
		hooks="$$(git rev-parse --absolute-git-dir)/hooks"; \
		mkdir -p "$$hooks"; \
		if [ "$$(git config --type=bool --get extensions.worktreeConfig 2>/dev/null)" != "true" ]; then \
			git config extensions.worktreeConfig true; \
		fi; \
		git config --worktree core.hooksPath "$$hooks"; \
	fi
	uv run --no-sync prek install

# Extra hook ids to skip, e.g. `make lint SKIP=gitleaks` (prek's --skip flag
# replaces the SKIP environment variable, so lint forwards it explicitly).
SKIP ?=
FILES ?=
BASE ?= main

lint: ## Run lint hooks on all files (or FILES=...)
ifeq ($(strip $(FILES)),)
	uv run --no-sync prek run --all-files --skip pytest $(addprefix --skip ,$(SKIP)) --show-diff-on-failure
else
	uv run --no-sync prek run --files $(FILES) --skip pytest $(addprefix --skip ,$(SKIP)) --show-diff-on-failure
endif

changed: ## Run lint hooks on files changed against BASE (default: main)
	@files=$$(git diff --name-only --diff-filter=d $(BASE) 2>/dev/null; git ls-files --others --exclude-standard); \
	if [ -n "$$files" ]; then \
		printf '%s\n' "$$files" | sort -u | tr '\n' '\0' | xargs -0 uv run --no-sync prek run --skip pytest $(addprefix --skip ,$(SKIP)) --show-diff-on-failure --files; \
	else \
		echo "No changed files against $(BASE)."; \
	fi

test: ## Run the fast tests with coverage
	uv run --no-sync prek run pytest --all-files --show-diff-on-failure

check: lint test ## Run lint and tests

build: ## Build the package and verify the artifacts
	uv run --no-sync pytest -m slow tests/packaging

slow: ## Run every slow test: subprocesses and packaging
	uv run --no-sync pytest -m slow -n auto

audit: ## Check the locked dependencies for known vulnerabilities
	uv audit --locked --preview-features audit-command

secrets: ## Scan the full git history for secrets (needs gitleaks)
	@command -v gitleaks >/dev/null || { echo "gitleaks not found: brew install gitleaks"; exit 1; }
	gitleaks git --redact --verbose

clean: ## Remove build outputs and tool caches
	rm -rf dist htmlcov .coverage .pytest_cache .ruff_cache .rumdl_cache .complexipy_cache
