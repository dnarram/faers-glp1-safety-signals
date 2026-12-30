# Report pages

**This file describes the report as built**, read from the page definitions
inside `report/Naranjo_David_TrabajoPBI.pbix` (2026-12-30). It replaces the
September design specification, which differed in several places (one scatter
instead of five, signals on matrix rows, a slicer panel behind bookmarks, a page
filter on the reaction group).

Canvas **1280 × 720**, six pages, **one argument**:

> The noise of spontaneous reporting hides the signal. Separate it and the signal
> appears — and it is not where you count, it is where you compare.

Five steps: **volume** (23,799 cases in 2021 → 97,063 in 2025) → **noise** (one
case in six describes no adverse reaction; 46.3% does not record why the drug was
taken) → **profile** (with the noise separated, nausea leads) → **limit**
(counting cannot find the rare: NAION ranks 139th of 8,397 terms) → **signal**
(comparing can: corrected for composition, two cells stand out).

Object names are the ones the model uses — see `data_model.md`. Measures are in
`dax_measures.md`. Colours and type are in `brand_application.md`.

## How the pages are stored

The report uses Power BI's enhanced report format (PBIR): every page, visual,
filter and bookmark is a JSON definition inside the `.pbix`, under
`Report/definition/`. The figures quoted in text boxes are computed from the
model's own data, and each export was reconciled against it (see
*Verification*).

Two behaviours of Power BI Desktop shaped the pages:

- **A 100% stacked bar with a legend field and no category renders empty.** The
  case-profile split is four plain bars instead.
- **A selection carries the source visual's own filters with it** — see the
  interaction note under page 1.

## Headline figures

| | |
|---|---|
| Analysable cases | **321,944** |
| Reactions | **877,933** (2.73 per case) |
| Serious cases | **96,574** (30.0%) |
| Deaths | **4,159** (1.29%) |
| Cases with a product-use error and no clinical reaction at all | **51,802 (16.1%)** |
| Window | 2021-01-01 to 2026-06-30 (2026 is a half year) |

## Every page

A 64px header band: `SimpleClaro.png`, the page title, a one-line subtitle that
states the page's hidden filters, and a **page navigator** with the active page
in copper, closed by a 2px copper rule. The cover carries the navigator in its
body instead.

In Power BI Desktop a button acts on **Ctrl + click**; a plain click selects it
for editing. In the service a plain click is enough.

Every designed filter is marked *hidden in view mode* — the brief's *filtros
ocultos*. They show in Desktop's filter pane with the crossed-eye icon.

**Typed figures and cross-filtering.** Text boxes and captions carry figures
generated at build time; they do not follow a selection. Two rules keep them
from becoming false when a reader clicks: a typed total that sits next to a live
visual says what it is (*321.944 sin filtrar*), and where a selection would
contradict a caption or blank a pre-filtered visual, that interaction is switched
off (pages 1 and 3, below).

---

## Page 0 — Portada

Title, molecules, the thesis, five scope figures (321,944 cases · 877,933
reactions · 7 molecules · 22 quarters · 47 DAX measures), provenance and method
lines, the navigator and the standing caveat. Text and shapes only: no query.

## Page 1 — Resumen

The thesis in under a minute: one sentence, five KPIs, the thesis chart, the
argument in five numbered steps.

| Visual | Type | Fields | Hidden filter (visual level) | Must read |
|---|---|---|---|---|
| KPI 1 | card | `[Casos]` | — | **321,944** |
| KPI 2 | card | `[Variación interanual %]` | `dim_calendario[Anio] = 2025` | **46.2%** |
| KPI 3 | card | `[% Casos graves]` | — | **30.0%** |
| KPI 4 | card | `[% Mortalidad]` | — | **1.29%** |
| KPI 5 | card | `[% con señal de interés]` | — | **11.8%** |
| Five scatters, one per signal | scatter | X `[Casos (por reacción)]` (log), Y `[ROR relativo]`, detail `dim_molecula[molecula_glp1]` | the signal's definition on `dim_reaccion`, and the five molecules with volume | NAION: semaglutide at 874 cases and **5.85** · Tiroidea: liraglutide at 339 and **2.43** |

**Frequency against disproportion** is the thesis drawn: five small panels share
a log X axis (5 to 9,000 cases) and a Y axis fixed at 0 to 6.5, with a dashed
line at 1 — the molecule's own baseline. A point is copper when
`[ROR relativo] ≥ 2` and slate otherwise; **the data picks the two copper
points**, not a hand-set colour. One panel per signal exists because three of the
five signals are term lists, and a term list cannot be a chart field without a
calculated column.

The five steps, each a text box generated from the data:

| # | Step | Figure |
|---|---|---|
| 1 | El volumen se dispara | 23,799 cases in 2021 · 97,063 in 2025 (+308% between 2021 and 2025) |
| 2 | Pero el volumen es ruidoso | 1 case in 6 · 16.1% (51,802) |
| 3 | Separado el ruido, el perfil es el esperado | Nausea 35,022, first (unfiltered: a dosing error, 35,356) |
| 4 | Contar no encuentra lo raro | rank 139 of 8,397 |
| 5 | La desproporción sí, y seis trimestres antes | 2023Q3 · with 5 cases |

The closing line states the regulatory coincidence in its weaker, accurate form:
the PRAC review for NAION and semaglutide, and the thyroid C-cell tumour boxed
warning on liraglutide's US label — **which semaglutide, dulaglutide and
tirzepatide carry too** (not exenatide as Byetta, nor lixisenatide; sourced in
`transformations.md` §4), so the second coincidence supports its signal less
than the first.

**Interactions switched off:** the five scatters filter neither the five KPI
cards nor one another. The card captions carry typed counts (*96.574 casos*), so
the cards are headline figures. Between the panels the reason is different:
a selection carries the source visual's
own visual-level filters with it, so a point clicked in NAION sent its three
terms to the other four panels, whose reaction filters share none of them, and
emptied all four. A click now highlights the point in its own panel and nothing
else; drillthrough from a point is unaffected.

## Page 2 — Ruido

Steps 2 and 3. **No page filter**: on this page the noise is the object of study.

| Visual | Type | Fields | Hidden filter (visual level) | Must read |
|---|---|---|---|---|
| Case profile | bar | `fact_caso[Perfil del caso]` × `[% de casos]` | — | **58.6% · 24.0% · 16.1% · 1.3%**, the 16.1% bar in copper |
| The finding, live | two cards | `[% solo error de producto]`; `[Casos solo error de producto]` | — | **16.1%** · **51,802** — the measures compute by inclusion–exclusion what the bar shows from the calculated column, and the two routes must agree |
| Top 10 · solo reacción clínica | bar | `dim_reaccion[pt]` × `[Casos (por reacción)]` | `grupo = "Reacción clínica"`, `categoria ≠ "Sin clasificar"`, Top 10 | Nausea **35,022** first |
| Top 10 · con errores de uso (hidden by default) | bar | the same | `categoria ≠ "Sin clasificar"`, Top 10 | Incorrect dose administered **35,356** first |
| Indication | bar | `dim_indicacion[grupo_indicacion]` × `[% de casos]` | — | Indicación desconocida **46.3%**, in copper |
| Seriousness by reporter | bar | `dim_ocupacion[occupation_es]` × `[% Casos graves]` | `fact_caso[src_quarter]` ≤ 2025q4 | Abogado 98.2% · Médico 67.3% · Consumidor **21.9%**, in copper |

**The bookmark pair** *Solo clínica* / *Con errores* swaps the two top-10
visuals, which occupy the same rectangle. Removing the group filter puts a dosing
error above nausea: the whole argument for the taxonomy in one click, and the
reason the hidden filter is locatable instead of invisible. The bookmarks apply
to those two visuals only and carry display state, not data.

The reporter chart states its own population in its subtitle (253,841 cases
through 2025Q4), because `occp_cod` is 87% null by 2026Q2. Its note quotes both
consumer shares with their denominators: 69.2% of the full window, 80.9% inside
this chart.

## Page 3 — Señal

Steps 4 and 5. **Hidden page filter: the five molecules with volume.**
Lixisenatide and albiglutide (2,501 cases) are not shown — nearly all their cells
are not evaluable — but stay inside the comparator, because `ROR intra-clase`
clears `dim_molecula`.

| Visual | Type | Fields | Hidden filter (visual level) | Must read |
|---|---|---|---|---|
| Detection curve | columns + lines | `dim_calendario[anio_trimestre]`; columns `[Casos acumulados (por reacción)]`; lines `[ROR IC95 inferior acumulado]`, `[Umbral de cribado]`, `[Cruce del umbral (a ≥ 5)]`, `[Apertura de la revisión del PRAC]` | the three NAION terms, semaglutide | diamond at **2023Q3**, 1.33 · square at **2025Q1**, 11.38 |
| Three hero text boxes | text | generated | — | **139** of 8,397 · **5.85×** (ROR 11.63, IC95 9.94–13.60) · **6** quarters |
| Relative ROR matrix | matrix | rows `dim_molecula[molecula_glp1]`; values `[Casos]`, `[Línea base de molécula]`, the five `[ROR relativo · …]` | — | the table below |
| Sensitivity | table | `dim_sensibilidad` columns and `[IC95 inferior en el cruce]` | — | 2023Q1 / 2023Q3 / 2024Q2 / 2024Q3 · 1.03 / 1.33 / 3.08 / 8.74 · 8 / 6 / 3 / 2 quarters |

The matrix, cell for cell. Cells are filled light copper from 1.4×, copper from
2×, dark copper from 3×:

| Molécula | Casos | Línea base | NAION | Tiroidea | MACE | Suicidalidad | Motilidad GI |
|---|---|---|---|---|---|---|---|
| Tirzepatida | 159,560 | 0.46 | 0.35 | 1.00 | 0.65 | 1.05 | 0.77 |
| Semaglutida | 91,504 | 1.99 | **5.85** | 0.84 | 0.85 | 1.51 | 1.40 |
| Dulaglutida | 48,551 | 0.95 | 0.13 | 0.74 | 1.62 | 0.37 | 1.26 |
| Liraglutida | 11,759 | 1.80 | 0.29 | **2.43** | 1.92 | 1.12 | 0.63 |
| Exenatida | 8,069 | 1.00 | n/e | 1.54 | 1.45 | 0.19 | 0.14 |

A blank cell means *not evaluable* (fewer than three cases), never "no signal".
Only two cells exceed 2×.

**This page carried a different page filter, and it was wrong.** Until the build
of 2026-12-30 the page filter was `dim_reaccion[grupo] = "Reacción clínica"`. It
intersected with the term list inside `ROR relativo · Suicidalidad` and dropped
*Intentional overdose*, so that column read 1.08 / 1.52 / 0.36 / 1.05 / 0.19 over
1,814 cases instead of the values above over 1,881. Every other cell was
unaffected. See `dax_measures.md`.

**Interactions switched off:** the curve, the matrix and the sensitivity table
do not filter one another. The curve is pinned to semaglutide and reads its
marker from `dim_sensibilidad`: a click on another molecule's row would blank
it, and a click on a sensitivity row would remove the marker.

Signal definitions: **NAION** 1,065 — three terms · **Tiroidea** 2,427 — the
category · **MACE** 4,881 — 15 terms · **Suicidalidad** 1,881 — 11 terms ·
**Motilidad GI** 8,250 — the category. **The selection of these five is ours**,
not an FDA designation, and the page says so.

## Page 4 — Contexto

Why the molecules are not comparable without correction, and when each arrived.
No hidden page filter: every measure here counts cases.

| Visual | Type | Fields | Hidden filter (visual level) | Must read |
|---|---|---|---|---|
| Slicers | slicer | `dim_molecula[molecula_glp1]`; `dim_pais[region]` | — | on-screen filters, with a *Borrar filtros* button |
| Quarterly series | line | `dim_calendario[anio_trimestre]`; `[Casos]`, `[Media móvil 4T]`, `[Hito FDA · aprobación]`, `[Hito FDA · nueva indicación]` | — | 2021Q1 **6,323** · 2026Q2 **40,793** · markers at 2021Q2, 2022Q2, 2023Q4 and 2024Q1 · the dashed average **starts at 2021Q4** (5,950), not before |
| Regulatory calendar | table | `dim_hito_regulatorio` date, brand, milestone | `in_study_window = TRUE` | four rows, no scrollbar: Wegovy 2021-06-04 · Mounjaro 2022-05-13 · Zepbound 2023-11-08 · Wegovy CV 2024-03-08 |
| Molecule × indication | matrix | rows molecule, columns `dim_indicacion[grupo_indicacion]`, `[Casos]`, fill by `[% de fila (indicación)]` | — | total **321,944** · tirzepatide **38,441** weight against **24,700** diabetes |
| Year on year | column | `dim_calendario[Anio]` × `[Variación interanual %]` | years 2022 to 2025 | **9.5% · 55.6% · 63.7% · 46.2%**, 2025 in copper |
| Half-year cards | card | `[Variación interanual %]`; `[Casos YTD]`; `[Casos trimestre anterior]` (captioned *Casos 2026Q1*) | year 2026; —; quarter 2026Q2 | **78.4%** · **68,103** · **27,310** |

**2026 is deliberately not on the yearly axis.** Half a year against full years
is not the same magnitude; it gets its own cards, like for like (68,103 cases in
Jan–Jun 2026 against 38,176 in Jan–Jun 2025).

The matrix is where page 3's bias comes from: 52.2% of tirzepatide's cases record
no indication against 38.0% of semaglutide's — the origin of the 0.46 and 1.99
baselines.

## Page 5 — Detalle

The drillthrough target: one row per case and reported reaction.

| | |
|---|---|
| Drillthrough fields | `dim_molecula[molecula_glp1]`, `dim_reaccion[categoria]`, `dim_reaccion[pt]` |
| On-screen filters | slicers for drug role, seriousness and report type |
| Cards | `[Casos (sensible a reacción)]` **321,944** · `[Reacciones]` **877,933** · `[Casos con señal de interés]` **38,046** when nothing is drilled |
| Table | case id, FDA date (`fda_dt`, the source string), molecule, indication, role, reaction term, category, signal flag, serious flag, country, report type |
| Back | a *← Volver* button in the header |

The file must be saved with the drillthrough filters **empty**. Desktop persists
whatever was last drilled, and a deliverable that opens on 87,572 semaglutide
cases instead of 321,944 looks like a wrong total.

---

## Mandatory features — where to find them

| Feature | Location |
|---|---|
| **Navigation** | the page navigator in every header, and on the cover |
| **On-screen filters** | slicers on pages 4 and 5 |
| **Hidden filters — page level** | page 3: the five molecules with volume |
| **Hidden filters — visual level** | pages 1 to 4, as listed in each table above |
| **Hidden filters — report level** | none: superseded versions and withdrawn cases are excluded earlier, in Power Query |
| **Drillthrough** | right-click a point, bar or matrix row on pages 1 to 4 → *Obtener detalles* → *Detalle* |
| **Bookmarks** | page 2: *Solo clínica* / *Con errores* over the top-10 |
| **Theme** | `brand/DNR_PowerBI_Theme.json` |

## Verification

**Against the data.** Four PDF exports of the report were reconciled with the
model's own data. The last full reconciliation covers **121 figures with no
mismatch**; the two exports after it were compared line by line with their
predecessor, and every difference was an intended one.

**Against the database.** The model was compared with PostgreSQL case by case —
the set of cases, every column, the reaction multiset, outcomes, molecule, role,
indication, the case-profile column and every relationship key — and agreed on
all of it, with the one exception documented in `transformations.md` §3.6 (the
age band).

**What the review of 2026-12-30 changed:**

| Finding | Where | Fix |
|---|---|---|
| `Media móvil 4T` understated in the first three quarters | page 4, dashed line | measure rewritten; blank until four quarters exist |
| A filter on `dim_reaccion` could reach the signal measures | none on any page as built | the five measures clear `dim_reaccion` first |
| Four texts on the cover failed the brand's own contrast rule (slate and copper on the raw canvas, 3.86:1 and 3.95:1) | page 0 | dark copper (5.72:1) and anthracite (8.91:1) |
| A click could contradict a typed caption or blank the detection curve | pages 1 and 3 | those interactions switched off; typed totals labelled *sin filtrar* |
| A point selected in one scatter emptied the other four | page 1 | the five panels no longer filter one another |
| "Common to the class" was false for the thyroid warning | pages 1 and 3 | names the three other molecules that carry it |
| "+308% in five years" — 2021 to 2025 is four | page 1 | "between 2021 and 2025" |
| `Casos (sensible a reacción)` and the product-use measures fed no visual | — | the Detalle case card and two cards on page 2 |
| Truncated labels (scatter ticks, the last case-profile bar); a scrollbar on the calendar | pages 1, 2 and 4 | three exact decades at 6pt; label band widened to 50%; calendar without subtitle |
| `grupo_edad` wrong for 3,276 cases | not used | hidden and documented; needs a refresh (`transformations.md` §3.6) |

Two of those fixes carried a gate, and both were observed in the export: the
dashed average on page 4 now starts at 2021Q4 (it used to start at 2021Q1, near
zero), and the signal matrix on page 3 is unchanged in all 29 cells.

**By hand.** Behaviour that no export shows was tested in Power BI Desktop: the
bookmark pair on page 2; *Borrar filtros* on page 4; a point clicked in one
scatter leaves the other four panels and the KPI cards as they were; a matrix
row clicked on page 3 does not blank the curve; drillthrough from a scatter
point and from a matrix row, and *Volver* on page 5. Drillthrough from a top-10
bar is configured the same way and was not exercised separately.

## Caveats that are on the pages, not only here

- **2026 is a half year** (to 30 June).
- **Reporter occupation is only valid through 2025Q4.**
- **The seriousness rate reflects who reports.**
- **FAERS counts reports, not patients**, and has no denominator: no incidence or
  causal claim follows from it.
- **A ROR is a reporting ratio, not a risk; a low one is not protective; a signal
  is a hypothesis.**
- **The detection curve is a reconstruction**, not a prospective run.

## Deliverables

- `report/Naranjo_David_TrabajoPBI.pbix`
- `report/Naranjo_David_TrabajoPBI.pdf` — the explanatory document, in Spanish,
  4 pages (max 5)
- the download manifest and the `data/external` CSVs, in place of the raw
  extracts
