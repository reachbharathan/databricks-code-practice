.PHONY: setup install install-brew install-uv install-gitleaks install-hooks sql-lint sql-format

SQL_DIR := sql

sql-lint:
	uv run sqlfluff lint $(or $(FILE),$(SQL_DIR))

sql-format:
	uv run sqlfluff fix $(or $(FILE),$(SQL_DIR))

install: setup

setup: install-brew install-uv install-gitleaks install-hooks
	@echo "Setup complete."

install-brew:
	@which brew > /dev/null 2>&1 || (echo "Installing Homebrew..." && /bin/bash -c "$$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)")

install-uv: install-brew
	@which uv > /dev/null 2>&1 || (echo "Installing uv..." && brew install uv)

install-gitleaks: install-brew
	@which gitleaks > /dev/null 2>&1 || (echo "Installing gitleaks..." && brew install gitleaks)

install-hooks: install-uv
	uv run pre-commit install
	@echo "pre-commit hooks installed."
