# DE Exam Flashcards

Maintain and extend the Databricks Data Engineer certification flashcard deck
stored in `reference_docs/flashcards/`.

## When to use

- The user asks to add, update, or review flashcards for the Databricks DE
  (Associate) certification.
- The user identifies a weak exam domain and wants cards for it.
- The user wants to convert course material or a coaching topic into cards.

## Deck layout

The deck does not exist yet. On the first request, create `reference_docs/flashcards/`
and only the domain file(s) needed, each with a title and an empty index table.
Do not pre-create empty files for unused domains.

One file per exam domain, in `reference_docs/flashcards/`:

| File | Exam domain |
|---|---|
| `01-databricks-intelligence-platform.md` | Databricks Intelligence Platform |
| `02-data-ingestion-and-loading.md` | Data Ingestion and Loading |
| `03-data-transformation-and-modelling.md` | Data Transformation and Modelling |
| `04-lakeflow-jobs.md` | Working with Lakeflow Jobs |
| `05-cicd-and-bundles.md` | Implementing CI/CD (Declarative Automation Bundles) |
| `06-troubleshooting-monitoring-optimization.md` | Troubleshooting, Monitoring, and Optimization |
| `07-governance-and-security.md` | Governance and Security |

Each file starts with a small index table of its cards.

## Card format

Every card follows this exact structure:

```markdown
### FC-<AREA>-<NNN> · <Topic>

**What:** one-line plain definition.
**When/Why:** when to use it and what problem it solves.
**Syntax:**

    -- exact runnable syntax (indented code block)

**Gotcha:** (optional) exam trap or common confusion.
**Source:** repo notebook path or docs reference.
**Docs:** one or more official Databricks documentation URLs (see below).
```

Rules:

- **One concept per card.** If a card needs two `###` blocks, split it.
- Card ID: `FC-` + area prefix (INTRO, ING, TRF, JOB, CICD, TRO, GOV) + zero-padded
  number, unique within the deck. Numbers are assigned sequentially; never reuse
  or renumber existing IDs.
- **Syntax must be exact.** Copy it from the primary sources, then adjust only
  to remove credentials or repo-specific noise.
- Primary sources, in order:
  1. This repo's `exercises/`, `pipeline-labs/` and `deep-dives/` notebooks
     (canonical for exam-style syntax). Never read `solutions/` unless the user asks.
  2. The session's verified quiz answers and coaching explanations.
  3. Official Databricks docs (only when the above don't cover it; cite the URL
     in **Source** and say you did so).
- **Mark version differences.** The course uses legacy names (DLT,
  `APPLY CHANGES INTO`, `dlt.table`). When the current product name differs
  (Spark Declarative Pipelines, `AUTO CDC INTO`, `CREATE FLOW`), show BOTH
  forms and label them `legacy` / `current`. The exam may use either.
- Keep **What**/`When/Why` to 1-3 lines each. The value is in the syntax block
  and the gotcha, not in prose.
- Never put real credentials in a card; use `<username>` / `<password>`.

## Docs links are mandatory

Every card MUST end with a **Docs:** line pointing at the official Databricks
documentation page(s) for its syntax or claim. Find pages via the docs index
`https://docs.databricks.com/llms.txt` (fetch it, grep for the topic), or via
the `databricks-docs` skill. Before inserting a link, verify it responds HTTP
200 (e.g. `curl -s -o /dev/null -w "%{http_code}" -L <url>`) — never guess URLs.
Prefer `https://docs.databricks.com/aws/en/...` canonical paths.

## Verification standard

The deck starts empty. Every card must have its syntax checked against the
primary sources above and its **Docs:** URL live-checked before insertion.
Re-verify a card's docs link when the card is edited. Mark claims confirmed
against the docs as "VERIFIED" in the gotcha.

## Adding cards

1. Find the right domain file (use the table above).
2. Read the file, take the next free number for that area.
3. Append the card before the trailing `---` review section, and add a row to
   the file's index table.
4. If the card came from a new coaching session or quiz, note that in
   **Source** so it can be traced later.

## Review workflow (how the user studies)

Each domain file ends with a `---` separator and a "How to review" section:
read the **What/When/Why**, hide the syntax block, write the syntax from
memory, then compare. Re-attempt cards that were wrong; skip cards recalled
perfectly twice in a row. When the user asks for a drill, pick cards from
their weakest domains first, and quiz them by showing only the topic line.
