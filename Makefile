.PHONY: install install-dev uninstall test lint

install:
	@command -v pipx >/dev/null 2>&1 || { echo "pipx not found. Install it with: brew install pipx && pipx ensurepath"; exit 1; }
	pipx install .

install-dev:
	pip3 install -e ".[dev]"

uninstall:
	pipx uninstall lynq

test:
	python3 -m pytest --tb=short -q

lint:
	python3 -m ruff check src/ tests/
