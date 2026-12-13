# TODO

Open items that are not blockers. Tags: `#todo` `#tech`.

---

## #todo #tech Make the repo serverless-safe for Shared Serverless

**Status:** not a blocker. Standard serverless notebooks already import
`src/dbpractice` through `sys.path`, so the library works today.

**Goal:** let Databricks build the notebook environment from the repo's
`pyproject.toml` automatically, so the `sys.path` bootstrap cell is no longer
needed.

**Why it is not done yet:** the repo's `pyproject.toml` is tuned for local
tooling (Python 3.14, PySpark as a runtime dependency). That conflicts with
serverless environment version 5, which is Python 3.12 and must not install
PySpark.

**Steps**

| # | Change | Why |
|---|---|---|
| 1 | Move `pyspark` from `[project].dependencies` to `[dependency-groups].dev` | Serverless runs `uv sync --no-dev`; installing PySpark on serverless stops the session |
| 2 | Relax `requires-python` from `>=3.14` to `>=3.12` | Serverless environment version 5 is Python 3.12 |
| 3 | Add `[tool.databricks.environment]` with `environment_version = "5"` | Tells Databricks which environment to match |
| 4 | Add the `hatchling` build backend and `[tool.hatch.build.targets.wheel] packages = ["src/dbpractice"]` | The project name `databricks-code-practice` does not match the `src/dbpractice` folder, so Hatchling cannot find the package |
| 5 | Run `uv lock` and commit `uv.lock` | Databricks needs a lock file that matches `pyproject.toml` |
| 6 | Verify: attach a notebook to Shared Serverless and import `dbpractice` without `sys.path` | Proves the project environment works |

**Done when:** a notebook attached to Shared Serverless imports `dbpractice`
with no `sys.path` cell, and `uv run pytest` still passes locally.

**Known issue from the first attempt:** `uv sync --check` failed with
`Operation not permitted` while reading `uv.lock` from `/Workspace`. If that
recurs after the steps above, the fallback is to remove `uv.lock` from the repo
so Databricks resolves from `pyproject.toml` directly. That is why step 1
matters.
