# Repository Index

## Directory Layout

```
exercises/                      # Upstream: focused reps (TODO cells + assertions)
  delta-lake/ elt/ streaming/   # Each has 00_Setup.py, numbered notebooks, setup/, solutions/
pipeline-labs/                  # Upstream: end-to-end medallion pipelines with synthetic data
deep-dives/                     # Upstream: single-topic hands-on labs

concepts/                       # Own markdown notes, one file per topic
  fundamentals/ python/ spark/ sql/ ecosystem/

src/dbpractice/                 # Own Python package, imported by notebooks
  schema_review.py              # Interactive schema review for any DataFrame
sql/                            # Own SQL checks (sqlfluff, dialect: databricks)
scripts/                        # Own helper scripts
tests/                          # pytest tests for src/ and scripts/

docs/
  repository-index.md           # This file

.opencode/                      # Agent, command and skill definitions
.databricks/aitools/skills/     # Databricks skills (tool-managed, gitignored)
```

`exercises/`, `pipeline-labs/` and `deep-dives/` come from the upstream project (CC BY-SA 4.0). They are excluded from ruff and the pre-commit hygiene hooks so they stay untouched. Keep personal solutions and notes out of them or work in a Databricks git folder copy.

## Concept Note Structure

```markdown
# <Topic>

## What
<one-line plain definition>

## Why
<the problem it solves / why it exists>

## How
<how it works, in simple mechanical steps>

## Example / Use case
<everyday analogy first, then a technical example (PySpark/SQL)>

## Created by
<only if a tool/technology: company/person + roughly when/why>
```

## Naming Conventions

| Item         | Pattern                                | Example                      |
|--------------|----------------------------------------|------------------------------|
| Concept note | `concepts/<category>/<snake_case>.md`  | `concepts/spark/shuffle.md`  |
| SQL file     | `sql/<snake_case>.sql`                 | `sql/databricks_validate.sql` |
| Script       | `scripts/<snake_case>.py`              | `scripts/example.py`         |
| Test         | `tests/test_<script>.py`               | `tests/test_example.py`      |

Categories: `fundamentals`, `python`, `spark`, `sql`, `ecosystem`.

### Playground files are ignored

Files named `*_playground.py`, `*_playground.ipynb` or `*_playground.sql` are
gitignored. Use that suffix for scratch files created in the Databricks UI, so
they never show up as changes or cause merge conflicts. Committed SQL uses
`*_validate.sql` instead, for example `sql/databricks_validate.sql`.

## Notebook Conventions (upstream material)

- Notebooks are Databricks source-format `.py` files (`# Databricks notebook source`, `# COMMAND ----------`, `# MAGIC` cells), not `.ipynb`.
- Exercise notebooks run `%run ./00_Setup`, which creates the `db_code` catalog and base tables.
- Target environment is Databricks Free Edition (serverless).

## Python Package

`src/dbpractice/` holds reusable helpers that notebooks import. Notebooks in a
Databricks Git folder add the package to `sys.path` before importing:

```python
import sys

notebook_path = (
    dbutils.notebook.entry_point.getDbutils()
    .notebook().getContext().notebookPath().get()
)
sys.path.append("/Workspace" + notebook_path.split("/notebooks/")[0] + "/src")

from dbpractice.schema_review import apply_casts, review_schema
```

Keep package modules free of Spark session creation and of catalog or path
constants, so they work from a notebook, a job, a pipeline and `pytest`.
Tests import the package through `tests/conftest.py`, which puts `src/` on
`sys.path`.

## Package Manager

Uses `uv` with Python 3.14 (pinned in `.python-version`). Runtime deps: `databricks-sdk`, `pandas`, `pyspark`, `sqlfluff`. Dev deps: `pre-commit`, `pytest`, `pytest-cov`, `ruff`.

## Commands

| Action                       | Command                  |
|------------------------------|--------------------------|
| Install / sync environment   | `uv sync`                |
| Full tool setup + hooks      | `make setup`             |
| Add a dependency             | `uv add <package>`       |
| Add a dev dependency         | `uv add --dev <package>` |
| Format                       | `uv run ruff format`     |
| Lint                         | `uv run ruff check`      |
| Lint SQL                     | `make sql-lint`          |
| Format SQL                   | `make sql-format`        |
| Run tests                    | `uv run pytest`          |
| Run all hooks                | `uv run pre-commit run --all-files` |

## Skills and Commands

- `de-coach`: explain concepts / Socratic coaching (never reveals exercise solutions unprompted)
- `answering-databricks-cert-questions` and `/cert`: exam question breakdowns
- `de-flashcards`: creates and maintains the certification flashcard deck in `reference_docs/flashcards/` (created on first use)
- `databricks-*`: Databricks skills installed with `databricks aitools install --path .databricks/aitools/skills`

## Updating This Index

When the repository structure changes (new directories, conventions, commands), update this file and commit the change.
