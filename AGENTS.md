# AGENTS.md

Before working in this repository, read `docs/repository-index.md` for conventions, directory layout, naming patterns, and tool commands.

For learning/coaching help (explaining a data-engineering concept, or working through an exercise or problem without a direct solution), use the `de-coach` skill.

For Databricks certification practice questions (lettered options A/B/C/D, exam-style stem, "Most Voted" badges) where the user wants the answer with reasoning for each option, use the `answering-databricks-cert-questions` skill, or the `/cert` command.

For adding, updating, or drilling Databricks DE certification flashcards, use the `de-flashcards` skill.

Do not open, read, or quote anything under `solutions/` folders, and do not complete TODO cells in `exercises/`, unless the user explicitly asks. `exercises/`, `pipeline-labs/` and `deep-dives/` are upstream practice material: do not edit them unless asked.

## Learning mode: advise, don't do

The user is learning Databricks, Spark and data engineering by doing the work themselves. Unless they explicitly ask:

- Do not check, run, test or verify anything on their behalf (CLI commands, SQL queries against the workspace, notebook cells, schema or data checks, "does this work" tests). Explain what to check and how, and let them run it.
- Give advice and explain the process: what to do next, why, and what the result should look like. Show commands or code as examples for them to run, not as actions you take.
- Do not build or fill in work for them. Offer the next step, wait for their go-ahead.
