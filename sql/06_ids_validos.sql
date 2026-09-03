-- 06_ids_validos.sql
-- CONTINGENCY, NOT PART OF THE PIPELINE. Nothing runs this automatically.
--
-- The surviving primaryid of every analysable case: latest version per caseid,
-- minus the cases the FDA has withdrawn. One column, 321,944 rows.
--
-- Power Query re-evaluates a query every time another query merges against it,
-- rather than caching the result. Merging the fact tables against demo_dedup
-- therefore rebuilds demo_dedup's whole chain each time, including the 830k-row
-- Table.Buffer in drug_principal -- which is what drove an 8 GB machine into
-- paging. This view is the escape hatch: Power BI reads it in about a second,
-- and the merges become trivial.
--
-- Apply ONLY if the lightweight Power Query key list still pages:
--   psql "$PGDSN" -v ON_ERROR_STOP=1 -f sql/06_ids_validos.sql
--
-- It restates the deduplication that Power Query already performs, which is why
-- it is the fallback and not the default. Before trusting it, check it agrees:
--   SELECT count(*) FROM faers_glp1.v_ids_validos;   -- must be 321,944
-- Power Query's demo_dedup must report the same figure. If the two disagree,
-- one of them is wrong and neither should be used until that is resolved.

CREATE OR REPLACE VIEW faers_glp1.v_ids_validos AS
WITH survivors AS (
    -- Latest version of each case. caseversion is text, so it is stripped to
    -- digits and cast: a text sort would place '10' before '9' and keep the
    -- wrong version.
    SELECT DISTINCT ON (caseid)
        primaryid,
        caseid
    FROM faers_glp1.demo
    ORDER BY
        caseid,
        nullif(regexp_replace(caseversion, '\D', '', 'g'), '')::int DESC NULLS LAST
)

SELECT
    s.primaryid,
    s.caseid
FROM survivors s
WHERE NOT EXISTS (
    SELECT 1
    FROM faers_glp1.deleted_cases d
    WHERE d.caseid = s.caseid
);

COMMENT ON VIEW faers_glp1.v_ids_validos IS
'Surviving primaryid per analysable case: latest caseversion, deleted cases '
'removed. Contingency for Power Query memory -- see docs/transformations.md.';
