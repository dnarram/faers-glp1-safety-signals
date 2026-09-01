# FAERS GLP-1 Safety Signals

A local data pipeline that turns the FDA's public adverse-event reporting data
into a Power BI report on the safety profile of GLP-1 receptor agonists
(semaglutide, liraglutide, dulaglutide, exenatide, tirzepatide and relatives —
the molecules behind Ozempic, Wegovy, Trulicity, Mounjaro and others).

The pipeline downloads the quarterly FAERS ASCII extracts, stages them in
PostgreSQL, filters them to cases involving a GLP-1 agonist, and exports a
curated schema that Power BI consumes. Master's in Data Science final project,
individual work.

## Data source

FDA Adverse Event Reporting System (FAERS), quarterly ASCII extracts:

<https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html>

Files are fetched from `https://fis.fda.gov/content/Exports/faers_ascii_<YYYY>q<N>.zip`.
Window: **2021q1 – 2026q2** (22 quarters). The raw extracts are far too large to
version or submit, so `data/raw/_download_manifest.csv` records exactly which
URL produced which quarter — that file *is* tracked, and serves as the
provenance record.

A second, much smaller origin lives in `data/external/`: hand-curated
enrichment tables (regulatory milestones, an outcome-code lookup, a clinical
grouping of reaction terms). These are versioned and are combined with the FAERS
data inside Power Query.

## Prerequisites

- macOS with [Postgres.app](https://postgresapp.com) (PostgreSQL 18) running
- [uv](https://docs.astral.sh/uv/)
- Windows machine with Power BI Desktop and a local PostgreSQL, for the report

## Setup

```bash
uv sync --extra dev
pre-commit install

cp .env.example .env          # then edit if your user/port differ
createdb faers
export PGDSN="postgresql://$(whoami)@localhost:5432/faers"
```

## Running the pipeline

The whole thing is driven by one script:

```bash
caffeinate -i ./run_pipeline.sh
```

It walks the 22 quarters one at a time, and for each one: downloads and extracts
the ZIP, loads every table into the `faers_raw` staging schema as `text`,
extracts the GLP-1 cases into `faers_glp1`, then deletes the raw files before
moving on. Peak disk use stays near one quarter (~1 GB) instead of the ~8 GB the
full window would occupy.

It takes hours. It is safe to interrupt: each finished quarter drops a marker in
`state/`, and a new run skips what is already done.

> **Do not re-run a quarter that has no `state/` marker but is already in
> `faers_glp1`.** The curated schema is append-only and not row-idempotent, so
> that duplicates the quarter. Start from `DROP SCHEMA faers_glp1 CASCADE` if in
> doubt.

### Running steps individually

```bash
# Download one quarter
uv run scripts/01_download_faers.py --start 2025q4 --end 2025q4 --out data/raw

# Inventory it without touching the database: row counts, column names,
# and a schema-drift report across quarters
uv run scripts/02_load_staging.py --src data/raw/2025q4 --dry-run

# Load it into staging
uv run scripts/02_load_staging.py --src data/raw/2025q4 --schema faers_raw

# Filter to GLP-1 cases and append to the curated schema
psql "$PGDSN" -v ON_ERROR_STOP=1 -f sql/03_extract_glp1.sql
```

## Handing the data to Power BI

Postgres runs on the Mac; Power BI Desktop runs on Windows. Rather than exposing
the database over the network, the curated schema is dumped and restored into a
local PostgreSQL on the Windows machine, so Power BI connects to `localhost`.

```bash
# On the Mac — plain SQL, so it restores on any reasonable server version
pg_dump -Fp --schema=faers_glp1 "$PGDSN" > faers_glp1.sql
```

```bash
# On Windows
createdb faers
psql -d faers -f faers_glp1.sql
```

The curated tables are also exported to `data/curated/*.csv`
(`sql/04_export_curated.sql`).

**What to submit.** The CSVs total ~350 MB and the dump ~380 MB, which will not
fit in a Classroom upload. The assignment allows citing the source URL when the
files cannot be attached, so submit instead: `data/raw/_download_manifest.csv`
(all 22 quarters with the exact URL each came from), the FAERS source URL above,
and a link to this repository. That is stronger provenance than a detached CSV,
because it demonstrates the result is reproducible.

**Troubleshooting:** if Power BI's PostgreSQL connector asks you to install a
provider, that is Npgsql. Recent Power BI Desktop builds bundle it.

## Layout

```
scripts/    numbered CLI entry points (thin wrappers over src/)
src/        importable pipeline logic
sql/        numbered SQL steps
tests/      pytest
data/       raw/ and curated/ are git-ignored; external/ is versioned
docs/       data dictionary, transformations, model design, DAX and page plans
```

`docs/transformations.md` is the living record of every transformation decision,
written as the work happens. The report's written component is drafted from it.

## Development

```bash
uv run pytest
uv run ruff check .
uv run mypy src scripts
pre-commit run --all-files
```

See `docs/invariants.md` for the project's correctness invariants — several of them are
rules whose violation produces a wrong number rather than an error.
