# FAERS GLP-1 Safety Signals

**From 351,600 raw adverse-event reports to one defensible finding.** A Power BI
report on the safety signals of GLP-1 receptor agonists — semaglutide,
tirzepatide, dulaglutide, liraglutide and their relatives, the molecules behind
Ozempic, Wegovy, Mounjaro and Trulicity — together with the pipeline that feeds
it and the checks that keep every number honest.

[![CI](https://github.com/dnarram/faers-glp1-safety-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/dnarram/faers-glp1-safety-signals/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-336791)
![Power BI](https://img.shields.io/badge/Power%20BI-report-F2C811)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

*Leer en español: [README.es.md](README.es.md)*

![The signal page of the report](docs/img/report/03_senal.png)

## The finding

> The noise of spontaneous reporting hides the signal. Separate it and the
> signal appears — and it is not where you count, it is where you compare.

| Step | What the data says |
|---|---|
| **1. Volume explodes** | 23,799 cases in 2021, 97,063 in 2025: +308% |
| **2. But volume is noisy** | One case in six — 51,802, or 16.1% — reports no adverse reaction at all, only a handling problem. 46.3% do not say why the drug was taken |
| **3. With the noise separated, the profile is the expected one** | Nausea leads with 35,022 cases. Unseparated, the headline would be a dosing error (35,356) |
| **4. Counting cannot find what is rare** | Ischaemic optic neuropathy (NAION) ranks 139th of 8,397 reaction terms |
| **5. Comparing can — six quarters early** | Against each molecule's own baseline, NAION × semaglutide stands at **5.85×** (874 cases). Screening flags it in 2023Q3 with five cases; the EMA's PRAC opens its review in 2025Q1 |

Only two cells survive the correction: NAION × semaglutide, and thyroid ×
liraglutide at 2.43×. Both coincide with documented regulatory concerns that
never entered the calculation.

**What this is not.** FAERS counts reports, not patients, and has no exposure
denominator. A reporting odds ratio measures disproportionality of *reporting*,
not risk; a low value is not protection; a signal is a hypothesis, never
causality. Nothing in this repository is medical advice.

## The report

Six pages, one argument. [`report/Naranjo_David_TrabajoPBI.pbix`](report/) opens
offline — the data is imported — and
[`report/Naranjo_David_TrabajoPBI.pdf`](report/Naranjo_David_TrabajoPBI.pdf) is
the explanatory document (in Spanish).

| | |
|---|---|
| **Resumen** — the thesis, five KPIs, the argument in five steps<br><br>![Resumen](docs/img/report/01_resumen.png) | **Ruido** — what actually gets reported<br><br>![Ruido](docs/img/report/02_ruido.png) |
| **Señal** — from frequency to disproportion<br><br>![Señal](docs/img/report/03_senal.png) | **Contexto** — why molecules are not comparable uncorrected<br><br>![Contexto](docs/img/report/04_contexto.png) |
| **Portada** — scope, provenance and method<br><br>![Portada](docs/img/report/00_portada.png) | **Detalle** — one row per case and reaction, the drillthrough target<br><br>![Detalle](docs/img/report/05_detalle.png) |

Navigation buttons on every page, on-screen slicers, 24 hidden filters, a
bookmark pair that shows what a hidden filter removes, and drillthrough from
scatter points, bars and matrix rows into the detail page. Page by page:
[`docs/report_pages.md`](docs/report_pages.md).

## How it works

```mermaid
flowchart LR
    A["FAERS quarterly extracts<br/>22 quarters · 1.5 GB zipped"] --> B["Staging<br/>PostgreSQL · every column as text"]
    B --> C["Curated schema<br/>GLP-1 cases only"]
    C --> E["Power Query<br/>dedup · withdrawn cases · principal molecule"]
    D["Reference CSVs<br/>reaction map · milestones · code tables"] --> E
    E --> F["Star schema<br/>2 facts · 8 dimensions · calendar"]
    F --> G["47 DAX measures"]
    G --> H["Report<br/>6 pages"]
```

| Stage | Where | What happens |
|---|---|---|
| **Download** | `scripts/01_download_faers.py` | Fetches each quarterly ZIP and extracts it atomically. `data/raw/_download_manifest.csv` records the exact URL every quarter came from |
| **Stage** | `scripts/02_load_staging.py` | Reads headers per file — FAERS changes layouts between quarters — and lands every column as `text` |
| **Select** | `sql/03_extract_glp1.sql` | Keeps the cases that name a GLP-1 molecule or brand. Selects and projects; it never denormalises |
| **Model** | Power Query + the Power BI model | Keeps the latest version of each case (351,600 → 322,358), removes withdrawn cases (→ **321,944**), resolves one principal molecule per case and merges the reference tables into a star schema |
| **Measure** | DAX | 47 measures in seven folders: time intelligence, the product-use finding by inclusion–exclusion, an intra-class reporting odds ratio with Woolf's confidence interval, and the same ratio relative to each molecule's baseline |
| **Report** | `report/` | Six pages built on the DNR theme (`brand/DNR_PowerBI_Theme.json`) |

The whole pipeline is one command, walks the 22 quarters one at a time and can be
re-run after an interruption without duplicating a quarter.

## Every number is checked

A wrong figure in this kind of work rarely raises an error: it looks plausible.
So the checks are part of the project.

- **Each documented figure has one definition.** [`docs/figures.toml`](docs/figures.toml)
  declares every number quoted in the documentation with the SQL that derives
  it. `scripts/verify_figures.py --all` re-derives all 56 from PostgreSQL; the
  part that needs no database runs in pre-commit and in CI.
- **Ratios must share a population, and documents must still carry their
  figures.** Both rules are enforced by the same harness.
- **The model was compared with the database case by case** — the set of cases,
  every column, the reaction rows, outcomes, molecule, role and indication.
- **The report was reconciled against its own data**: 121 figures read from the
  exported pages, no mismatch.
- **82 tests** cover the pipeline's failure modes: a headerless file read as if
  it had a header, an interrupted extraction mistaken for a finished one, a
  quarter appended twice.

What the checks found, and what remains open, is written down rather than
hidden: see *Known limitations* in
[`docs/transformations.md`](docs/transformations.md).

## Getting started

### Open the report

Download [`report/Naranjo_David_TrabajoPBI.pbix`](report/) and open it in a
recent Power BI Desktop. In Desktop, buttons need **Ctrl + click**. More in
[`report/README.md`](report/README.md).

### Reproduce the data

Requirements: [uv](https://docs.astral.sh/uv/), PostgreSQL 18 and about 2 GB of
free disk.

```bash
uv sync --extra dev
pre-commit install

cp .env.example .env          # then edit if your user or port differ
createdb faers
export PGDSN="postgresql://$(whoami)@localhost:5432/faers"

./run_pipeline.sh             # hours; on macOS, prefix with: caffeinate -i
```

For each quarter the driver downloads and extracts the ZIP, loads every table
into the `faers_raw` staging schema, appends the GLP-1 cases to `faers_glp1` and
deletes the raw files before moving on, so peak disk use stays near one
extracted quarter.

> **Do not re-run a quarter by hand once it is in `faers_glp1`.** The curated
> schema is append-only and not row-idempotent. The driver guards against it;
> manual steps do not. Start from `DROP SCHEMA faers_glp1 CASCADE` if in doubt.

<details>
<summary>Running the steps one by one</summary>

```bash
# Download one quarter
uv run scripts/01_download_faers.py --start 2025q4 --end 2025q4 --out data/raw

# Inventory it without touching the database: row counts and column names
uv run scripts/02_load_staging.py --src data/raw/2025q4 --dry-run

# Load it into staging
uv run scripts/02_load_staging.py --src data/raw/2025q4 --schema faers_raw

# Filter to GLP-1 cases and append to the curated schema
psql "$PGDSN" -v ON_ERROR_STOP=1 -f sql/03_extract_glp1.sql
```

</details>

### Hand the data to Power BI

Power BI Desktop runs on Windows. When PostgreSQL runs elsewhere, dump the
curated schema and restore it into a local PostgreSQL next to Power BI, so the
report connects to `localhost` and no database is exposed over the network.

```bash
pg_dump -Fp --schema=faers_glp1 "$PGDSN" > faers_glp1.sql   # where the data is
createdb faers && psql -d faers -f faers_glp1.sql           # next to Power BI
```

### Verify

```bash
uv run pytest
uv run ruff check . && uv run mypy
uv run scripts/verify_figures.py --all       # needs PGDSN
pre-commit run --all-files
```

## Repository layout

```
report/      the Power BI report and its explanatory document
src/         importable pipeline logic (download, staging, figure harness)
scripts/     thin CLI entry points, numbered in execution order
sql/         numbered SQL steps, run by psql
tests/       pytest
data/        external/ is versioned; raw/ and curated/ are not
docs/        the living documentation, and the figure manifest
brand/       the Power BI theme
```

## Documentation

| Document | What it records |
|---|---|
| [`docs/transformations.md`](docs/transformations.md) | Every transformation decision, with the figure that controls it, and the known limitations |
| [`docs/data_model.md`](docs/data_model.md) | The star schema as built: tables, relationships, hidden columns |
| [`docs/dax_measures.md`](docs/dax_measures.md) | The 47 measures, with the value each must return |
| [`docs/report_pages.md`](docs/report_pages.md) | The six pages, visual by visual, and how they were verified |
| [`docs/data_dictionary.md`](docs/data_dictionary.md) | The FAERS tables and fields the project reads |
| [`docs/reaction_category_review.md`](docs/reaction_category_review.md) | The clinical review of the reaction grouping |
| [`docs/brand_application.md`](docs/brand_application.md) | How the DNR identity maps onto the report |
| [`docs/invariants.md`](docs/invariants.md) | The correctness rules of the project |

## Data and licences

- **FAERS** — FDA Adverse Event Reporting System, quarterly ASCII extracts,
  public domain: <https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html>.
  Window 2021Q1–2026Q2. The extracts are too large to version;
  `data/raw/_download_manifest.csv` is the provenance record.
- **Reference tables** in `data/external/` — FAERS code tables transcribed from
  the FDA's documentation, FDA approval milestones and EMA PRAC actions (each
  row with its official source URL), and a clinical grouping of reaction terms.
  That grouping is hand-built; it is **not** MedDRA.
- **Code** — [MIT](LICENSE). The DNR name and logo that appear in the report are
  not covered by that licence.

## Author

David Naranjo Ramírez — final project of the Power BI module, Master's in Data
Science.
