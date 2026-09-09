# Report pages

Every figure below is verified against SQL. A visual that disagrees is wrong.

## Headline figures

| | |
|---|---|
| Analysable cases | **321,944** |
| Reactions | **877,933** (2.73 per case) |
| Serious cases | **96,574** (30.0%) |
| Deaths | **4,159** (1.29%) |
| **Cases with no adverse reaction at all — only product-use error** | **51,802 (16.1%)** |
| Window | 2021-01-01 to 2026-06-30 (2026 is a half year) |

## Pages

| Page | Purpose | Key visuals |
|---|---|---|
| 0. Portada | Title, scope, source, window | text, navigation buttons |
| 1. Resumen ejecutivo | Readable in under a minute | KPI cards; quarterly trend; top-10 **clinical** reactions; the 16.1% split |
| 2. Evolución temporal | Time intelligence + regulatory context | quarterly line with `dim_hito_regulatorio` markers, YoY %, 4-quarter moving average |
| 3. Análisis cruzado | Molecule x indication x category | matrix, age band and sex distribution |
| 4. Detalle | Maximum granularity, drillthrough target | case-level matrix |

## Page 1 — the two visuals that carry the report

**Top clinical reactions, by cases** (the product-use group is excluded here —
that is the hidden page filter):

| Cases | Reaction |
|---|---|
| 35,022 | Nausea |
| 22,382 | Injection site pain |
| 20,428 | Diarrhoea |
| 19,678 | Vomiting |
| 13,119 | Constipation |
| 12,385 | Blood glucose increased |
| 10,934 | Fatigue |
| 10,146 | Decreased appetite |

Nausea leading is the point: once medication errors are separated out, the
clinical profile is the expected one. Without that separation
`Incorrect dose administered` outranks it, and the report's headline becomes a
medication error rather than a clinical signal.

**The 16.1% split** — a donut or stacked bar over all 321,944 cases:

| Cases | Share | |
|---|---|---|
| 188,799 | 58.6% | Clinical reaction only |
| 77,279 | 24.0% | Both |
| **51,802** | **16.1%** | **Product-use error only** |
| 4,064 | 1.3% | Non-informative terms only |

## Page 3 — molecule x indication

The cross-dimension analysis the assignment asks for. Tirzepatide is reported
more for weight control than for diabetes; dulaglutide is almost purely
diabetes:

| Molecule | Diabetes | Weight | Unknown | Total |
|---|---|---|---|---|
| Tirzepatida | 26,191 | **33,213** | 79,556 | 159,560 |
| Semaglutida | 25,389 | 12,041 | 29,592 | 91,504 |
| Dulaglutida | 17,310 | **225** | 22,650 | 48,551 |
| Liraglutida | 2,880 | 1,363 | 3,412 | 11,759 |

## Mandatory features

- **Drillthrough:** from pages 2 and 3 into page 4, filtered by the selected
  molecule or reaction category. Page 4 carries the drillthrough filter and a
  back button.
- **Bookmarks:** (a) show/hide the slicer panel on pages 2 and 3; (b) a *reset
  filters* bookmark restoring the default state.
- **Visible filters:** slicers for date range, molecule, country, seriousness.
- **Hidden filters**, documented rather than invisible:
  - report level: deleted cases and superseded versions already excluded in
    Power Query;
  - page level (1, 2, 3): reaction group restricted to `Reacción clínica`, so
    the clinical analysis is not dominated by dosing errors — the excluded
    volume is shown on page 1 instead of being silently dropped;
  - visual level: `Sin clasificar` excluded from the top-N visuals.
- **Navigation:** button menu on every page.
- **Theme:** one custom JSON theme across all pages.

## Caveats that must be visible in the report, not only in the document

- **2026 is a half year** (to 30 June). On any yearly chart it will look like a
  collapse. Label it. The year-on-year measure compares like with like — January
  to June 2026 against January to June 2025, +78.4% — so the growth reading is
  the honest one.
- **Reporter occupation is only valid through 2025q4**: `occp_cod` is 87% null
  by 2026q2. Cap or label any visual using it.
- **The seriousness rate reflects who reports.** Consumers file 69% of cases and
  record an outcome 22% of the time, against a physician's 69%.

## Deliverables

- `Naranjo_David_TrabajoPBI.pbix`
- `Naranjo_David_TrabajoPBI.pdf` (max 5 pages)

Raw FAERS is too large to submit: `data/raw/_download_manifest.csv` plus the
source URL cover the data-origin requirement.
