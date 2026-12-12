ENV_FILE ?= .env
SET ?= public
SEED ?= prose-bench-v0
RUFF ?= uvx ruff@0.17.7
PYRIGHT ?= uvx --with pyarrow --with pyarrow-stubs pyright@1.1.414

.PHONY: lint typecheck format fetch tasks briefs check

# The checks: the ruff lint rules, the ruff format check, the file
# header check, the pyright type check and markdownlint. An indent that
# is not two spaces fails the format check.
lint:
	$(RUFF) check .
	$(RUFF) format --check .
	python3 scripts/check_headers.py
	$(PYRIGHT)
	bunx markdownlint-cli2 "**/*.md" "#data" "#node_modules"

# Strict mode is set in the [tool.pyright] table of pyproject.toml.
typecheck:
	$(PYRIGHT)

format:
	$(RUFF) check --fix .
	$(RUFF) format .
	python3 scripts/check_headers.py --fix

fetch:
	python3 -m build.fetch all

tasks:
	python3 -m build.make_tasks --set $(SET) --seed $(SEED)

briefs:
	ENV_FILE=$(ENV_FILE) python3 -m build.briefs --set $(SET)

check:
	python3 -m build.make_tasks --set $(SET) --seed $(SEED) --check
