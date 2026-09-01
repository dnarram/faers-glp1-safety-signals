-- 04_export_curated.sql
-- Exports the curated GLP-1 schema to CSV for the Power BI handoff and for the
-- data files that accompany the report. Raw FAERS extracts are far too large to
-- submit, so these plus data/raw/_download_manifest.csv are the data deliverable.
--
-- Run from the project root so the relative paths resolve:
--   psql "$PGDSN" -v ON_ERROR_STOP=1 -f sql/04_export_curated.sql
--
-- \copy (not COPY) is used deliberately: it writes client-side, so it needs no
-- superuser rights and lands the files on this machine.

\copy (SELECT * FROM faers_glp1.demo)          TO 'data/curated/demo.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.drug)          TO 'data/curated/drug.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.reac)          TO 'data/curated/reac.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.outc)          TO 'data/curated/outc.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.indi)          TO 'data/curated/indi.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.ther)          TO 'data/curated/ther.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.rpsr)          TO 'data/curated/rpsr.csv'          WITH (FORMAT csv, HEADER)
\copy (SELECT * FROM faers_glp1.deleted_cases) TO 'data/curated/deleted_cases.csv' WITH (FORMAT csv, HEADER)
