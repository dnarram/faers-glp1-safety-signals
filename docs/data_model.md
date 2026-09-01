# Data model

Star schema, built in the Power BI model (not in SQL — see `transformations.md`).

## Grain

FAERS relates cases, drugs and reactions many-to-many. Joining drugs to
reactions in one table multiplies rows (a fan trap), so two fact tables share
the dimensions instead:

| Table | Grain | Approx. rows | Use |
|---|---|---|---|
| `fact_reaccion` | one row per surviving case × reported reaction (PT) | ~1.4 M | reaction analysis |
| `fact_caso` | one row per surviving case | ~350 k | unduplicated case KPIs |

Both are dated by **`fda_dt`** (no nulls; `event_dt` is ~59% null).

Counting cases from `fact_reaccion` requires `DISTINCTCOUNT`, never `COUNTROWS`;
`fact_caso` exists so the headline KPIs cannot get this wrong.

## Dimensions

| Dimension | Key | Source | Notes |
|---|---|---|---|
| `dim_calendario` | `fecha` | built in Power Query | marked as date table; covers 2021-01-01 → 2026-06-30 |
| `dim_farmaco` | `molecula` | `drug` | one principal molecule per case (see transformations §3.4) |
| `dim_reaccion` | `pt` | `reac` + `reaction_category_map.csv` | two levels: `category` (8, for legends) and `category_detail` (17, for the detail page). Own clinical grouping, not MedDRA |
| `dim_desenlace` | `outc_cod` | `outcome_codes.csv` | FDA-documented codes |
| `dim_paciente` | `primaryid` | `demo` | sex, age band |
| `dim_notificador` | `primaryid` | `demo` + `report_source_codes.csv` | occupation, country |
| `dim_rol` | `role_cod` | `role_codes.csv` | PS/SS/C/I/DN |
| `dim_hito_regulatorio` | `milestone_date` | `regulatory_milestones.csv` | overlay on the temporal page |

## Relationships

- All relationships one-to-many, single direction, from dimension to fact.
- `dim_calendario[fecha]` 1→* `fact_caso[fda_dt]` and `fact_reaccion[fda_dt]`.
- No bidirectional filters: the two fact tables share dimensions, and
  bidirectional filtering across a shared dimension creates ambiguous paths.

## Hidden fields

Hidden from the field pane: `primaryid`, `caseid`, `caseversion`, `drug_seq`,
all raw date keys, and the join columns of every lookup — they serve the model,
not the reader.
