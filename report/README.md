# The report

| File | What it is |
|---|---|
| `Naranjo_David_TrabajoPBI.pbix` | The Power BI report: six pages, 13 tables, 47 DAX measures. The data is imported, so it opens and can be explored offline. |
| `Naranjo_David_TrabajoPBI.pdf` | The explanatory document (Spanish, 4 pages): data, transformations, model, measures, pages and conclusions. |

## Opening it

- Use a recent Power BI Desktop: the file is saved in the enhanced report
  format.
- In Desktop, buttons need **Ctrl + click**; in the Power BI service a plain
  click is enough.
- The theme asks for the *Inter* typeface. Without it installed, Desktop falls
  back to Segoe UI and nothing else changes.
- Drillthrough: right-click a scatter point (page 1), a top-10 bar (page 2) or a
  matrix row (pages 3 and 4) → *Obtener detalles* → *Detalle*.
- Bookmarks: the *Solo clínica* / *Con errores* pair on page 2.

## Refreshing it

Exploring needs nothing. Refreshing needs the two origins the queries point to:
a local PostgreSQL holding the `faers_glp1` schema (see the root README) and the
CSV files of `data/external/`, whose path is set in each Power Query source
step.

Page by page, the report is described in [`docs/report_pages.md`](../docs/report_pages.md).
