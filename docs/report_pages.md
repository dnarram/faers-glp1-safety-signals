# Report pages

Requirements checklist from the assignment, with where each is satisfied.

| Page | Purpose | Key visuals |
|---|---|---|
| 0. Portada | Title, scope, data window, source | text + navigation buttons |
| 1. Resumen ejecutivo | Readable in under a minute | KPI cards (Casos, % graves, mortales), trend line, top-10 **clinical** reaction bar, and a dedicated visual for the 23.0% product-use finding (see below) |
| 2. Evolución temporal | Time intelligence + regulatory context | quarterly line with `dim_hito_regulatorio` overlay, YoY %, 4-quarter moving average |
| 3. Análisis cruzado | Molecule × reaction category | matrix/heatmap, distribution by age band and sex |
| 4. Detalle | Maximum granularity, drillthrough target | detail matrix down to case level |

## The 23% product-use visual (executive summary)

74,242 cases — 23.0% — report **no clinical reaction at all**, only dosing errors
or device problems. This is a headline finding for a self-injected drug class,
not a methodological footnote, and it gets its own visual: a donut or stacked bar
splitting cases into *clinical only* (57.2%) / *both* (19.8%) / *product use
only* (23.0%), with a one-line caption.

It also explains, in plain sight, why the clinical pages filter that category
out — the reader sees the excluded volume rather than wondering where it went.

## Mandatory features

- **Drillthrough:** from pages 2 and 3 into page 4, filtered by the selected
  molecule or reaction category. Page 4 carries the drillthrough filter and a
  back button.
- **Bookmarks:** (a) show/hide the slicer panel on pages 2 and 3; (b) a *reset
  filters* bookmark restoring the default state.
- **Visible filters:** slicers for date range, molecule, country and
  seriousness.
- **Hidden filters:** applied in the filter pane, documented rather than
  invisible —
  - report level: deleted cases excluded, non-surviving case versions excluded;
  - page level (2, 3): `role_cod` restricted to PS/SS, so concomitant
    medications do not distort attribution; **and reaction category is
    restricted to exclude `Product use and administration`**, so the clinical
    analysis is not dominated by dosing errors — the 23.0% is shown on the
    executive page instead of being silently dropped;
  - visual level: blank/unknown preferred terms excluded from the top-N visuals.
- **Navigation:** button menu present on every page.
- **Theme:** single custom JSON theme applied across all pages.

## Visible caveats inside the report

Two limits must be readable in the report itself, not only in the documento
explicativo:

- Any visual split by **reporter occupation** carries a note that `occp_cod` is
  87% null by 2026q2, so that dimension is only valid **through 2025q4**. Either
  cap the visual's date filter at 2025q4 or label it.
- The seriousness KPI carries a note that its denominator is all cases, and that
  69.2% of cases are consumer-reported with a 22.3% outcome-recording rate
  against a physician's 68.9%.

## Deliverables

- `Naranjo_David_TrabajoPBI.pbix`
- `Naranjo_David_TrabajoPBI.pdf` (max 5 pages)

Raw FAERS extracts are too large to submit; `data/raw/_download_manifest.csv`
plus the source URL in the README cover the "ficheros de datos originales"
requirement, and `data/curated/*.csv` ships the processed data.
