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
| `dim_farmaco` | `molecula` | `drug` | one principal molecule per case, three role tiers so all 351,596 resolve (transformations §3.4) |
| `dim_reaccion` | `pt` | `reac` + `reaction_category_map.csv` | two levels: `category` (8, for legends) and `category_detail` (17, for the detail page). Own clinical grouping, not MedDRA |
| `dim_desenlace` | `outc_cod` | `outcome_codes.csv` | FDA-documented codes |
| `dim_paciente` | `primaryid` | `demo` | sex (~18% null), age band (~30-42% null); both stable across quarters |
| `dim_notificador` | `rept_cod` | `demo` + `report_type_codes.csv` | **`rept_cod`, 0% null in all 22 quarters** (PER 240,066; EXP 99,365; DIR 11,055; 30DAY 1,009; 5DAY 105). `occp_cod` is a secondary attribute only — 87% null by 2026q2 — with an explicit *Unknown* member |
| `dim_rol` | `role_cod` | `role_codes.csv` | PS/SS/C/I/DN |
| `dim_hito_regulatorio` | `milestone_date` | `regulatory_milestones.csv` | overlay on the temporal page |

## Relationships

- All relationships one-to-many, single direction, from dimension to fact.
- `dim_calendario[fecha]` 1→* `fact_caso[fda_dt]` and `fact_reaccion[fda_dt]`.
- No bidirectional filters: the two fact tables share dimensions, and
  bidirectional filtering across a shared dimension creates ambiguous paths.

## Hidden fields

`rpsr` yields no dimension (3.2% of cases) and `ther` supports no time-to-onset
page (42.1%). Neither is modelled. `indi`, at 97.2%, is.

`grupo_indicacion` is an **attribute of the case dimension**, not a separate
table: `indi` is filtered to the principal molecule's `drug_seq` and reduced to
one row per case, which removes a many-to-many relationship from the model.

Hidden from the field pane: `primaryid`, `caseid`, `caseversion`, `drug_seq`,
all raw date keys, and the join columns of every lookup — they serve the model,
not the reader.
