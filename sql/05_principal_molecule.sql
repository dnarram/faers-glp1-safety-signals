-- 05_principal_molecule.sql
-- CONTINGENCY, NOT PART OF THE PIPELINE. Nothing runs this automatically.
--
-- Resolving one principal molecule per case means grouping 1.76M drug rows by
-- primaryid and picking a winner. Power Query does that work locally and on an
-- 8 GB machine it can take minutes per refresh; the same rule runs here in about
-- two seconds. Apply this view only if the Power Query refresh exceeds five
-- minutes, then point the model's principal-molecule query at it instead.
--
-- It was never applied: the model resolves the molecule in Power Query (query
-- "faers_glp1 drug_principal"), with the same three tiers. Two differences are
-- worth knowing before applying this view. It returns the raw active-ingredient
-- string, not one of the seven molecule names, so the name mapping would still
-- be done downstream. And it breaks ties by drugname where Power Query does not;
-- that changes nothing today, because no case has two different molecules tied
-- on (tier, drug_seq).
--
--   psql "$PGDSN" -v ON_ERROR_STOP=1 -f sql/05_principal_molecule.sql
--
-- Gates once applied:
--   SELECT count(*) FROM faers_glp1.v_principal_molecule;              -- 351,596
--   SELECT count(*) FROM faers_glp1.v_principal_molecule
--    WHERE molecule IS NULL;                                           -- 0
--   SELECT count(*) FROM faers_glp1.v_principal_molecule
--    WHERE role_cod IN ('PS','SS');                                    -- 307,608

CREATE OR REPLACE VIEW faers_glp1.v_principal_molecule AS
WITH pattern AS (
    SELECT
        '(SEMAGLUTIDE|LIRAGLUTIDE|DULAGLUTIDE|EXENATIDE|TIRZEPATIDE|LIXISENATIDE|ALBIGLUTIDE'
        || '|OZEMPIC|WEGOVY|RYBELSUS|VICTOZA|SAXENDA|TRULICITY|BYETTA|BYDUREON|MOUNJARO'
        || '|ZEPBOUND|ADLYXIN|LYXUMIA|SOLIQUA|XULTOPHY|TANZEUM|EPERZAN)' AS glp1
),

glp1_rows AS (
    SELECT
        d.primaryid,
        d.caseid,
        d.role_cod,
        d.drugname,
        d.prod_ai,
        nullif(regexp_replace(d.drug_seq, '\D', '', 'g'), '')::int AS drug_seq_num
    FROM faers_glp1.drug d, pattern p
    WHERE upper(coalesce(d.prod_ai, '')) ~ p.glp1
       OR upper(coalesce(d.drugname, '')) ~ p.glp1
),

-- Three tiers, not two. Restricting to PS then SS leaves 43,988 cases (12.5%)
-- with no molecule at all -- an empty slice in every legend -- because the GLP-1
-- was only ever reported as concomitant, interacting or not administered. The
-- third tier resolves them; role_cod stays on the row so strict attribution is
-- one slicer away.
ranked AS (
    SELECT
        primaryid,
        caseid,
        role_cod,
        drugname,
        prod_ai,
        row_number() OVER (
            PARTITION BY primaryid
            ORDER BY
                CASE role_cod
                    WHEN 'PS' THEN 0
                    WHEN 'SS' THEN 1
                    ELSE 2
                END,
                drug_seq_num NULLS LAST,
                drugname
        ) AS rn
    FROM glp1_rows
)

SELECT
    primaryid,
    caseid,
    role_cod,
    drugname,
    prod_ai,
    -- prod_ai is the active ingredient and is preferred; drugname is the
    -- reported name and is the only thing present when prod_ai is empty.
    upper(coalesce(nullif(prod_ai, ''), drugname)) AS molecule,
    role_cod IN ('PS', 'SS') AS is_suspect
FROM ranked
WHERE rn = 1;

COMMENT ON VIEW faers_glp1.v_principal_molecule IS
'One GLP-1 molecule per case. Tiers: PS, then SS, then any remaining role; '
'ties broken by lowest drug_seq. Contingency for Power Query performance.';
