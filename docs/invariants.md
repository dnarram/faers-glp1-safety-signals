# Invariants and conventions

These are correctness rules, not preferences. Breaking one produces a wrong
result rather than an error, which is why they are written down.

## Invariants

1. **The curated schema is append-only and not row-idempotent.** Running
   `sql/03_extract_glp1.sql` twice over the same staged quarter duplicates that
   quarter. `run_pipeline.sh` guarantees one run per quarter through
   `state/*.done` and through `faers_glp1.load_log`. Never re-run a quarter
   without either its marker or a `DROP SCHEMA`.

2. **SQL selects and projects; it never denormalises.** `03_extract_glp1.sql`
   picks the GLP-1 `primaryid` set and copies the columns through. The star
   schema is built in the Power BI model, where the modelling work belongs. Do
   not add joins to the SQL.

3. **Deduplication produces surviving `primaryid`, never `caseid`.** A case
   revised across quarters has several `primaryid`, each with its own `reac`,
   `drug` and `outc` rows. Filtering facts by `caseid` keeps superseded
   versions and silently inflates the fact table. `caseid` is only for grouping
   versions and for the `deleted_cases` anti-join.

4. **`fda_dt` is the calendar key.** It has no nulls; `event_dt` is 57.5% null.

5. **`data/raw/` never enters git.** The one tracked file under it is
   `_download_manifest.csv`, the provenance record.

6. **`data/external/reaction_category_map.csv` is not MedDRA.** It is a
   hand-built clinical grouping. MedDRA's hierarchy is licensed, so the term
   "SOC" must not appear in any filename, column or document here.

7. **Regulatory dates require a source.** Every row of
   `regulatory_milestones.csv` and `prac_actions.csv` carries a `source_url` to
   an official FDA or EMA page. A date that cannot be verified does not go in the
   file. Plausible-looking invented dates are the failure mode to avoid.

8. **A documented figure has one definition.** Every number quoted in `docs/`
   is declared in `docs/figures.toml` with the query that derives it, and
   `scripts/verify_figures.py` re-derives it. A figure that is not in the
   manifest is not to be quoted.

## Conventions

- English for code, comments, docstrings and documentation. The report and its
  explanatory document are in Spanish.
- Line length 100 (`ruff`). Full type annotations on functions in `src/` and
  `scripts/`; tests are exempt.
- `pathlib.Path` over `os.path`.
- Comments explain *why*, not *what*: they record the FAERS quirks the code copes
  with (partial dates, schema drift between quarters, ragged lines) at the point
  where it copes with them.
- Stream large files. FAERS quarterly tables run to millions of rows;
  `iter_rows` is a generator on purpose.
- Every column lands in staging as `text`. FAERS dates are frequently partial
  (`20230000`) and would abort a typed `COPY`. Typing belongs downstream.

## CLI contract

`scripts/01_download_faers.py` and `scripts/02_load_staging.py` keep their
paths, names and flags (`--start`, `--end`, `--out`, `--keep-zip`, `--src`,
`--schema`, `--dsn`, `--dry-run`). `run_pipeline.sh` depends on them and a
test asserts the parsers still accept them. Refactor behind the CLI, never
through it.
