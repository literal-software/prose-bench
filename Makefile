ENV_FILE ?= .env
SET ?= public
SEED ?= prose-bench-v0
RUFF ?= uvx ruff@0.17.7
PYRIGHT ?= uvx --with pyarrow --with pyarrow-stubs --with anthropic \
	--with openai --with pytest pyright@1.1.414

.PHONY: setup setup-local lint test typecheck format fetch tasks briefs check

# A virtual environment in .venv with the optional packages: the two
# SDKs for the adapters, pyarrow for the build and pytest. Editors use
# it to find the types of these packages.
setup:
	uv venv --allow-existing --python 3.11
	uv pip install -r pyproject.toml --extra build --extra anthropic \
		--extra openai --extra test pyarrow-stubs

# The packages for the local detector. They are separate because
# they are large, and only `--second-detector fakespot` uses them.
setup-local: setup
	uv pip install -r pyproject.toml --extra local

# The checks: the ruff lint rules, the ruff format check, the file
# header check, the pyright type check and markdownlint. An indent that
# is not two spaces fails the format check.
lint:
	$(RUFF) check .
	$(RUFF) format --check .
	python3 scripts/check_headers.py
	$(PYRIGHT)
	bunx markdownlint-cli2 "**/*.md" "#data" "#node_modules" "#.venv"

# The unit tests. They use fake clients, so no API key and no network
# are necessary. Run `make setup` first.
test:
	.venv/bin/python -m pytest -q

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
