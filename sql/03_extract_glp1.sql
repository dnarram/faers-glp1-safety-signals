-- 03_extract_glp1.sql
-- Extracts the GLP-1 receptor agonist cases from whatever quarter is currently
-- sitting in the faers_raw staging schema, and appends them to faers_glp1.
--
-- Runs once per quarter. It is idempotent at table level (CREATE IF NOT EXISTS)
-- but NOT at row level: running it twice on the same staged quarter duplicates
-- that quarter's rows. The driver script guarantees one run per quarter.
--
-- Every column is read through to_jsonb(t)->>'name'. That is deliberate: FAERS
-- changes its column layout between quarters, and a missing key yields NULL
-- instead of aborting the whole load.


-- The whole quarter loads as one transaction: either it all lands or none of
-- it does. It also keeps the temp table alive across the statements below.
BEGIN;

CREATE SCHEMA IF NOT EXISTS faers_glp1;

-- ---------------------------------------------------------------------------
-- 1. Cases of interest in the staged quarter
-- ---------------------------------------------------------------------------
-- Both molecule names and brand names are tested against BOTH fields. Testing
-- each pattern against only its "natural" field silently dropped real cases:
-- reporters routinely type "SEMAGLUTIDE 7mg" or "Tirzepatide 7.5 mg SQ weekly"
-- into drugname and leave prod_ai empty. That cost 9 cases in 2025q4 alone
-- (25,223 selected instead of 25,232) and compounds across 22 quarters.
--
-- The pattern is declared once in a CTE so the two checks cannot drift apart.
CREATE TEMP TABLE tmp_ids ON COMMIT DROP AS
WITH pattern AS (
    SELECT
        '(SEMAGLUTIDE|LIRAGLUTIDE|DULAGLUTIDE|EXENATIDE|TIRZEPATIDE|LIXISENATIDE|ALBIGLUTIDE'
        || '|OZEMPIC|WEGOVY|RYBELSUS|VICTOZA|SAXENDA|TRULICITY|BYETTA|BYDUREON|MOUNJARO'
        || '|ZEPBOUND|ADLYXIN|LYXUMIA|SOLIQUA|XULTOPHY|TANZEUM|EPERZAN)' AS glp1
)

SELECT DISTINCT to_jsonb(d) ->> 'primaryid' AS primaryid
FROM faers_raw.drug d, pattern p
WHERE upper(coalesce(to_jsonb(d) ->> 'prod_ai', '')) ~ p.glp1
   OR upper(coalesce(to_jsonb(d) ->> 'drugname', '')) ~ p.glp1;

CREATE INDEX ON tmp_ids (primaryid);

-- ---------------------------------------------------------------------------
-- 2. Curated tables
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS faers_glp1.demo (
    primaryid text, caseid text, caseversion text, i_f_code text,
    event_dt text, mfr_dt text, init_fda_dt text, fda_dt text, rept_dt text,
    rept_cod text, mfr_sndr text, age text, age_cod text, age_grp text,
    sex text, wt text, wt_cod text, to_mfr text, occp_cod text,
    reporter_country text, occr_country text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.drug (
    primaryid text, caseid text, drug_seq text, role_cod text, drugname text,
    prod_ai text, val_vbm text, route text, dose_vbm text, dechal text,
    rechal text, exp_dt text, nda_num text, dose_amt text, dose_unit text,
    dose_form text, dose_freq text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.reac (
    primaryid text, caseid text, pt text, drug_rec_act text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.outc (
    primaryid text, caseid text, outc_cod text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.indi (
    primaryid text, caseid text, indi_drug_seq text, indi_pt text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.ther (
    primaryid text, caseid text, dsg_drug_seq text, start_dt text, end_dt text,
    dur text, dur_cod text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.rpsr (
    primaryid text, caseid text, rpsr_cod text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.deleted_cases (
    caseid text, src_quarter text);

CREATE TABLE IF NOT EXISTS faers_glp1.load_log (
    src_quarter text, table_name text, rows_added bigint,
    loaded_at timestamptz DEFAULT now());

-- ---------------------------------------------------------------------------
-- 3. Append the quarter
-- ---------------------------------------------------------------------------
INSERT INTO faers_glp1.demo
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'caseversion', j ->> 'i_f_code',
       j ->> 'event_dt', j ->> 'mfr_dt', j ->> 'init_fda_dt', j ->> 'fda_dt',
       j ->> 'rept_dt', j ->> 'rept_cod', j ->> 'mfr_sndr', j ->> 'age',
       j ->> 'age_cod', j ->> 'age_grp',
       coalesce(j ->> 'sex', j ->> 'gndr_cod'),
       j ->> 'wt', j ->> 'wt_cod', j ->> 'to_mfr', j ->> 'occp_cod',
       j ->> 'reporter_country', j ->> 'occr_country', j ->> 'src_quarter'
FROM faers_raw.demo t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

-- All drug rows of the selected cases, not only the GLP-1 ones: concomitant
-- medication is needed to reason about interactions.
INSERT INTO faers_glp1.drug
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'drug_seq', j ->> 'role_cod',
       j ->> 'drugname', j ->> 'prod_ai', j ->> 'val_vbm', j ->> 'route',
       j ->> 'dose_vbm', j ->> 'dechal', j ->> 'rechal', j ->> 'exp_dt',
       j ->> 'nda_num', j ->> 'dose_amt', j ->> 'dose_unit', j ->> 'dose_form',
       j ->> 'dose_freq', j ->> 'src_quarter'
FROM faers_raw.drug t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

INSERT INTO faers_glp1.reac
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'pt', j ->> 'drug_rec_act',
       j ->> 'src_quarter'
FROM faers_raw.reac t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

INSERT INTO faers_glp1.outc
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'outc_cod', j ->> 'src_quarter'
FROM faers_raw.outc t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

INSERT INTO faers_glp1.indi
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'indi_drug_seq', j ->> 'indi_pt',
       j ->> 'src_quarter'
FROM faers_raw.indi t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

INSERT INTO faers_glp1.ther
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'dsg_drug_seq', j ->> 'start_dt',
       j ->> 'end_dt', j ->> 'dur', j ->> 'dur_cod', j ->> 'src_quarter'
FROM faers_raw.ther t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

INSERT INTO faers_glp1.rpsr
SELECT j ->> 'primaryid', j ->> 'caseid', j ->> 'rpsr_cod', j ->> 'src_quarter'
FROM faers_raw.rpsr t, LATERAL (SELECT to_jsonb(t)) AS x(j)
WHERE j ->> 'primaryid' IN (SELECT primaryid FROM tmp_ids);

-- Deleted-case files are not present in every quarter.
DO $$
BEGIN
    IF to_regclass('faers_raw.deleted_cases') IS NOT NULL THEN
        INSERT INTO faers_glp1.deleted_cases
        SELECT j ->> 'caseid', j ->> 'src_quarter'
        FROM faers_raw.deleted_cases t, LATERAL (SELECT to_jsonb(t)) AS x(j);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 4. Log what this quarter contributed
-- ---------------------------------------------------------------------------
INSERT INTO faers_glp1.load_log (src_quarter, table_name, rows_added)
SELECT (SELECT max(src_quarter) FROM faers_raw.demo), 'cases_selected',
       (SELECT count(*) FROM tmp_ids);

SELECT 'GLP-1 cases selected in this quarter: ' || count(*) AS result FROM tmp_ids;

COMMIT;
