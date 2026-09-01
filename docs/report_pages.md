# Report pages

Requirements checklist from the assignment, with where each is satisfied.

| Page | Purpose | Key visuals |
|---|---|---|
| 0. Portada | Title, scope, data window, source | text + navigation buttons |
| 1. Resumen ejecutivo | Readable in under a minute | KPI cards (Casos, % graves, mortales), trend line, top-10 reaction bar |
| 2. Evolución temporal | Time intelligence + regulatory context | quarterly line with `dim_hito_regulatorio` overlay, YoY %, 4-quarter moving average |
| 3. Análisis cruzado | Molecule × reaction category | matrix/heatmap, distribution by age band and sex |
| 4. Detalle | Maximum granularity, drillthrough target | detail matrix down to case level |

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
    medications do not distort attribution;
  - visual level: blank/unknown preferred terms excluded from the top-N visuals.
- **Navigation:** button menu present on every page.
- **Theme:** single custom JSON theme applied across all pages.

## Deliverables

- `Naranjo_David_TrabajoPBI.pbix`
- `Naranjo_David_TrabajoPBI.pdf` (max 5 pages)

Raw FAERS extracts are too large to submit; `data/raw/_download_manifest.csv`
plus the source URL in the README cover the "ficheros de datos originales"
requirement, and `data/curated/*.csv` ships the processed data.
