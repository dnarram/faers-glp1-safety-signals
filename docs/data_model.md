# Data model

**This file records the model that exists**, not the model that was designed.
Every name below was read out of the `.pbix` itself with
`INFO.VIEW.TABLES/COLUMNS/MEASURES/RELATIONSHIPS()`; the model view is
`docs/img/modelo.png`.

**Last read on 2026-12-30** from `report/Naranjo_David_TrabajoPBI.pbix`: 13 tables, 9 relationships, 4 calculated columns and **47 measures**. The
first inventory (2026-09-14) had 31 measures and four open items (31 − `DIAG` +
two cumulative measures added in September + fifteen for the report layer = 47); the section
*Resolved since the first inventory* at the end records what changed.

Anything added here is either read from the model or marked as pending.

Star schema, built in the Power BI model rather than in SQL — the assignment
grades *Modelado* on the model, so flattening it in SQL would hide the work
being assessed.

## Grain

FAERS relates cases, drugs and reactions many-to-many. Joining drugs to
reactions in one table multiplies rows (a fan trap), so two fact tables share
the dimensions instead:

| Table | Grain | Rows | Power Query source |
|---|---|---|---|
| `fact_caso` | one row per surviving case | 321,944 | `faers glp1 demo` |
| `fact_reaccion` | one row per surviving case × reported reaction | 877,933 | `faers glp1 reac` |

Counting cases from `fact_reaccion` requires `DISTINCTCOUNT`, never `COUNTROWS`;
`fact_caso` exists so the headline KPIs cannot get this wrong.

## `fact_caso` — 28 columns

| Column | Type | Note |
|---|---|---|
| `primaryid` | Text | key; also the join to `fact_reaccion` |
| `caseid` | Text | hidden — grouping only |
| `fda_dt` | Text | the raw FAERS string, `YYYYMMDD` |
| **`fecha_fda`** | **Date** | **the typed date, and the actual calendar key** |
| `rept_cod` | Text | → `dim_notificador` |
| `role_cod` | Text | → `dim_rol` |
| `molecula_glp1` | Text | → `dim_molecula` |
| `grupo_indicacion` | Text | → `dim_indicacion` |
| `pais_codigo` | Text | → `dim_pais` |
| `ocupacion_codigo` | Text | → `dim_ocupacion` |
| `occp_cod`, `occr_country` | Text | raw values kept alongside the mapped keys |
| `age`, `age_cod` | Text | raw |
| `edad_anios` | **Text** | normalised age — **stored as text, so it cannot be used in arithmetic** |
| `grupo_edad` | Text | the age band. Note: **`grupo_edad`, not `banda_edad`** |
| `sex`, `src_quarter`, `indi_pt` | Text | |
| `DE` `LT` `HO` `DS` `CA` `RI` `OT` | Number | the seven pivoted outcome flags — the *columnas dinámicas* requirement |
| `es_grave` | True/False | Power Query column, not DAX |
| **`Perfil del caso`** | Text (calculated) | the four-way case split — see below |

### `Perfil del caso`

A DAX calculated column that classifies every case into one of four mutually
exclusive buckets. **Verified against the database: it reproduces the report's
split exactly** — Solo reacción clínica 188,799 · Ambos 77,279 · Solo error de
producto 51,802 · Solo términos no informativos 4,064, summing to 321,944.

It is the axis of the 100% stacked bar on page 2, and it already exists.

## `fact_reaccion` — 2 columns

`primaryid` and `pt`. That is all.

**It carries no date column.** Date filtering reaches reactions through
`fact_caso`, which is possible only because of the fact-to-fact relationship
below. Any quarterly reaction visual depends on that chain.

## Dimensions — nine tables

| Dimension | Key | Other columns | Source |
|---|---|---|---|
| `dim_calendario` | `Date` | `Anio`, `Trimestre`, `AnioTrimestre`, `NumMes`, `NombreMes`, `AnioMes`, `DiaSemana`, `NumDiaSemana`, `anio_trimestre`, `anio_trimestre_orden` | DAX `CALENDAR(2021-01-01, 2026-06-30)` |
| `dim_reaccion` | `pt` | `category_es`, `grupo_es`, `categoria`, `grupo`, `is_signal_of_interest`, `es_categoria_clinica` | `reac` + `reaction_category_map.csv` |
| `dim_molecula` | `molecula_glp1` | `principio_activo`, `marcas_principales`, `mecanismo` | `dim_molecula.csv` |
| `dim_indicacion` | `grupo_indicacion` | `descripcion`, `es_indicacion_util`, `orden` | `dim_indicacion.csv` |
| `dim_pais` | `codigo_pais` | `nombre_pais`, `region`, `es_iso` | `country_iso.csv` |
| `dim_notificador` | `rept_cod` | `report_type_en`, `report_type_es`, `is_expedited` | `report_type_codes.csv` |
| `dim_ocupacion` | `occp_cod` | `occupation_en`, `occupation_es`, `is_healthcare`, `in_fda_table` | `occupation_codes.csv` |
| `dim_rol` | `role_cod` | `role_en`, `role_es`, `is_suspect` | `role_codes.csv` |
| `dim_accion_prac` | `action_date` | 8 more, incl. `action_type` and `source_url` | `prac_actions.csv` |
| `dim_hito_regulatorio` | `milestone_date` | 8 more, incl. `brand`, `milestone_es`, `application_number`, `in_study_window`, `source_url` | `regulatory_milestones.csv` |
| `dim_sensibilidad` | `umbral_min_casos` | `trimestre_cruce`, `casos_acumulados`, `ror`, `ic95_inferior`, `trimestres_antes_prac`, `es_el_citado` | `deteccion_sensibilidad.csv` |

Plus `_Medidas`, an empty table holding the 47 measures.

**`dim_calendario` is a `Time`-type table**, which is what "marked as a date
table" looks like in the metadata. Its key is **`Date`**, not `fecha`.

**`dim_accion_prac`, `dim_hito_regulatorio` and `dim_sensibilidad` are
deliberately unrelated** to everything else. They are disconnected annotation
tables, a standard pattern — not orphan dimensions. Measures read them (the PRAC
opening date, the four FDA milestones inside the window, the threshold
sensitivity rows) and they must not filter anything. Note that every column of
`dim_sensibilidad` except `ror` and `ic95_inferior` was imported as **text**,
including `es_el_citado` (`"TRUE"` / `"FALSE"`) — measures compare it as a
string.

### Dimensions that do NOT exist

Earlier drafts of this file named four tables the model does not contain:

- **`dim_farmaco`** — it is `dim_molecula`, keyed on `molecula_glp1`.
- **`dim_paciente`** — patient attributes (`sex`, `edad_anios`, `grupo_edad`)
  live on `fact_caso`. There is no patient dimension.
- **`dim_desenlace`** — `outc` was pivoted to seven flag columns on `fact_caso`,
  so there is no `outc_cod` key left for a dimension to attach to. The outcome
  lookup exists as a CSV but is not in the model.
- A related **`dim_hito_regulatorio`**. The table now exists, but as a
  disconnected annotation table, not as a dimension joined to the calendar.

## Relationships — nine, all single-direction

Every one is many-to-one from the fact side, single filter direction.

| From | To |
|---|---|
| `fact_caso[fecha_fda]` | `dim_calendario[Date]` |
| `fact_caso[molecula_glp1]` | `dim_molecula[molecula_glp1]` |
| `fact_caso[grupo_indicacion]` | `dim_indicacion[grupo_indicacion]` |
| `fact_caso[pais_codigo]` | `dim_pais[codigo_pais]` |
| `fact_caso[rept_cod]` | `dim_notificador[rept_cod]` |
| `fact_caso[ocupacion_codigo]` | `dim_ocupacion[occp_cod]` |
| `fact_caso[role_cod]` | `dim_rol[role_cod]` |
| `fact_reaccion[pt]` | `dim_reaccion[pt]` |
| **`fact_reaccion[primaryid]`** | **`fact_caso[primaryid]`** |

### The fact-to-fact relationship, and why the model works

The last one is not dimension-to-fact, and it is load-bearing twice over:

1. **Every case-level filter reaches reactions through it.** `dim_molecula`
   attaches only to `fact_caso`; the disproportionality measures count
   `DISTINCTCOUNT(fact_reaccion[primaryid])`. The filter travels
   `dim_molecula → fact_caso → fact_reaccion`, which works because
   `fact_reaccion` is the many side. The same chain carries the calendar.
2. **`Casos (sensible a reacción)` needs it to exist.** `CROSSFILTER` flips an
   existing relationship; it cannot create one. That measure is the project's
   answer to the brief's *"revisa cardinalidad y dirección de los filtros"*, and
   it works.

So the blanket claim "all relationships are dimension to fact" was wrong, and
correcting it improves the defence rather than weakening it: the one exception
is deliberate, single-direction, and doing real work.

## Calculated columns — four, in DAX

The brief asks for these explicitly (§3). Four exist as genuine DAX calculated
columns; everything else was built in Power Query.

| Column | Table | Purpose |
|---|---|---|
| `Perfil del caso` | `fact_caso` | the four-way split, the axis of page 2's bar |
| `es_categoria_clinica` | `dim_reaccion` | restricts the `ROR relativo` baseline to the 11 classified clinical categories |
| `anio_trimestre` | `dim_calendario` | the quarterly axis label, `2021Q1` |
| `anio_trimestre_orden` | `dim_calendario` | sorts the above chronologically |

`es_grave`, `grupo_edad`, `edad_anios`, `pais_codigo`, `ocupacion_codigo` and
`fecha_fda` are **Power Query** columns, not DAX. Both kinds count as
transformation work, but only the four above are *columnas calculadas* in the
sense the brief means.

## Hidden fields

Hidden from the field pane today: `caseid`, `fda_dt`, `rept_cod`, `age`,
`age_cod`, `occp_cod`, `occr_country`, `role_cod`, `molecula_glp1`,
`grupo_indicacion`, `edad_anios`, `pais_codigo`, `ocupacion_codigo`, and the key
columns of every lookup — they serve the model, not the reader.

`primaryid` is hidden on both fact tables (it was visible at the first
inventory).

**Six auxiliary columns were the last to be hidden (2026-12-30):** `dim_calendario[anio_trimestre_orden]` (a sort key),
`dim_calendario[AnioTrimestre]` (the unused copy of the quarter label),
`dim_reaccion[es_categoria_clinica]` (used only by `ROR relativo`),
`dim_indicacion[orden]` (an unused sort key), `fact_caso[fecha_fda]` (the date
users should reach through `dim_calendario`) and `fact_caso[grupo_edad]`, which
is **wrong for 3,276 cases** — see below. The model hides 41 columns in
all. What
stays visible is what a reader can use: attributes, labels and the outcome
flags.

## Known defect — `grupo_edad` and `edad_anios`

Wrong for every age not given in years or decades: 3,276 cases (1.0%) sit in
`Sin edad` that belong in a band. Cause, numbers and the one-line fix are in
`transformations.md` §3.6. No visual or measure uses either column. The fix
needs a refresh of `fact_caso`; until then the column is hidden and must not be
used.

## Redundancy kept on purpose

Three pairs where one concept is stored twice. None is wrong today; each is a
place where the two copies can drift apart later.

| Pair | Where | Which one the measures use |
|---|---|---|
| `category_es` / `categoria` | `dim_reaccion` | **`categoria`** |
| `grupo_es` / `grupo` | `dim_reaccion` | **`grupo`** |
| `AnioTrimestre` / `anio_trimestre` | `dim_calendario` | `anio_trimestre` (the `2021Q1` form) |

The `*_es` pair came in with the CSV and was kept after the null-fill; the
report reads the short names. Hide the unused copy of each rather than deleting
it, so the merge does not break.

## Resolved since the first inventory

Read from the `.pbix`:

1. `regulatory_milestones.csv` is imported as `dim_hito_regulatorio`, and
   `deteccion_sensibilidad.csv` as `dim_sensibilidad`.
2. `Casos suicidalidad` carries the 11-term list and returns **1,881**.
3. The `ROR *` measures sit in the display folder `7 Desproporcionalidad`.
4. The `DIAG` measure is gone.
5. Fifteen measures were added for the report layer and every count measure got
   a thousands separator — see `dax_measures.md`, *Measures added for the report
   layer*. They were applied as two TMDL scripts in Power BI Desktop's TMDL view;
   **no column, table or relationship changed**, so no refresh was needed.

**Changed on 2026-12-30 (measures only, no refresh):** `Media móvil 4T` returns
blank until four quarters exist, and the five `ROR relativo · …` measures clear
`dim_reaccion` before applying their own set. Nothing else changed: 47
measures, the same lineage tags, and all thirteen tables identical row for row
before and after.

One discrepancy with the SQL figures was known: the model
assigns **159,560** cases to tirzepatide and **91,504** to semaglutide, where
the figure harness used to give 159,561 and 91,503. **It is not a tie.** It is one case,
primaryid 266875171, whose principal drug row is the compounded
`CYANOCOBALAMIN\SEMAGLUTIDE\TIRZEPATIDE`. The model tests the molecule names
semaglutide-first and the harness tested tirzepatide-first. The harness now
follows the model's order, so both give 159,560 and 91,504; every other case
agrees row for row (set of cases, molecule, role, indication, outcomes,
reactions) with what SQL derives from the database.
