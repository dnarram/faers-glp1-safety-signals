#!/usr/bin/env bash
#
# run_pipeline.sh - downloads, stages, filters and purges FAERS one quarter at
# a time, so peak disk usage stays at roughly one extracted quarter instead of
# all 22 (the ZIPs alone add up to 1.5 GB; see data/raw/_download_manifest.csv).
#
# Re-runnable after an interruption, at any point of a quarter:
#   - an extraction that did not finish is discarded and redone (01_download);
#   - a quarter that reached the curated schema is recognised by load_log even
#     if the run died before writing its marker, and is not appended twice;
#   - the run exits non-zero if any quarter of the window is still missing.
# The curated schema itself is append-only: these guards are what keep a quarter
# from being loaded twice, not the SQL.
#
# Usage:
#   export PGDSN="postgresql://$(whoami)@localhost:5432/faers"
#   ./run_pipeline.sh

set -euo pipefail

QUARTERS="2021q1 2021q2 2021q3 2021q4 \
          2022q1 2022q2 2022q3 2022q4 \
          2023q1 2023q2 2023q3 2023q4 \
          2024q1 2024q2 2024q3 2024q4 \
          2025q1 2025q2 2025q3 2025q4 \
          2026q1 2026q2"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
mkdir -p state logs data/raw data/curated

# The project interpreter, not whatever python3 is first on PATH: only the
# project venv has psycopg installed.
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || { echo "ERROR: $PY not found. Run: uv sync --extra dev"; exit 1; }

LOG="logs/pipeline_$(date +%Y%m%d_%H%M%S).log"
MIN_FREE_GB=15

log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }

# --- preflight -------------------------------------------------------------
if [ -z "${PGDSN:-}" ]; then
    echo "ERROR: PGDSN is not set."
    echo 'Run: export PGDSN="postgresql://'"$(whoami)"'@localhost:5432/faers"'
    exit 1
fi

command -v psql >/dev/null 2>&1 || { echo "ERROR: psql not found on PATH."; exit 1; }
"$PY" -c "import psycopg" 2>/dev/null || {
    echo "ERROR: psycopg is not installed. Run: uv sync --extra dev"
    exit 1
}
psql "$PGDSN" -c "SELECT 1;" >/dev/null || { echo "ERROR: cannot connect with PGDSN."; exit 1; }

for f in scripts/01_download_faers.py scripts/02_load_staging.py sql/03_extract_glp1.sql; do
    [ -f "$f" ] || { echo "ERROR: missing $f"; exit 1; }
done

free_gb() { df -g . | awk 'NR==2 {print $4}'; }

# True when sql/03 already committed this quarter. sql/03 writes load_log in the
# same transaction as the rows, so this is the authoritative record; state/*.done
# is written a few lines later and a run can die in between. Without this check
# that window re-appends the quarter on the next run -- more rows, no error.
quarter_in_curated() {
    local q="$1" has_log rows
    has_log="$(psql "$PGDSN" -Atc "SELECT to_regclass('faers_glp1.load_log') IS NOT NULL")"
    [ "$has_log" = "t" ] || return 1
    rows="$(psql "$PGDSN" -Atc "SELECT count(*) FROM faers_glp1.load_log WHERE src_quarter = '${q}'")"
    [ "${rows:-0}" -gt 0 ]
}

log "Pipeline start. Log: $LOG"
log "Free disk: $(free_gb) GB"

# --- main loop -------------------------------------------------------------
DONE=0
SKIPPED=0
for Q in $QUARTERS; do
    if [ -f "state/${Q}.done" ]; then
        SKIPPED=$((SKIPPED + 1))
        continue
    fi

    if quarter_in_curated "$Q"; then
        log "$Q : already in faers_glp1 (load_log) but had no marker - writing it, not re-extracting"
        rm -rf "data/raw/$Q"
        touch "state/${Q}.done"
        SKIPPED=$((SKIPPED + 1))
        continue
    fi

    if [ "$(free_gb)" -lt "$MIN_FREE_GB" ]; then
        log "STOP: less than ${MIN_FREE_GB} GB free. Free up space and re-run."
        exit 1
    fi

    log "=== $Q : downloading ==="
    # `set -e` would abort the whole run on a quarter the FDA has not
    # published yet, making the skip below unreachable. Capture the status
    # of the python process (not tee) and decide explicitly.
    set +e
    "$PY" scripts/01_download_faers.py --start "$Q" --end "$Q" --out data/raw 2>&1 | tee -a "$LOG"
    dl_rc=${PIPESTATUS[0]}
    set -e

    if [ "$dl_rc" -ne 0 ] || [ ! -d "data/raw/$Q" ]; then
        # Not published yet, or the network failed: the two look the same from
        # here. The quarter stays without a marker and is reported at the end.
        log "$Q : download did not complete, skipping"
        continue
    fi

    log "=== $Q : loading into staging ==="
    "$PY" scripts/02_load_staging.py --src "data/raw/$Q" --schema faers_raw 2>&1 | tee -a "$LOG"

    log "=== $Q : extracting GLP-1 cases ==="
    psql "$PGDSN" -v ON_ERROR_STOP=1 -f sql/03_extract_glp1.sql 2>&1 | tee -a "$LOG"

    log "=== $Q : purging raw files ==="
    rm -rf "data/raw/$Q"

    touch "state/${Q}.done"
    DONE=$((DONE + 1))
    log "$Q : COMPLETE. Free disk: $(free_gb) GB"
done

# --- summary ---------------------------------------------------------------
MISSING=""
for Q in $QUARTERS; do
    [ -f "state/${Q}.done" ] || MISSING="$MISSING $Q"
done

log "Finished. $DONE quarters processed, $SKIPPED already done."
log "Row counts in the curated schema:"
psql "$PGDSN" -c "
SELECT 'demo' AS tabla, count(*) AS filas, count(DISTINCT caseid) AS casos FROM faers_glp1.demo
UNION ALL SELECT 'drug', count(*), count(DISTINCT caseid) FROM faers_glp1.drug
UNION ALL SELECT 'reac', count(*), count(DISTINCT caseid) FROM faers_glp1.reac
UNION ALL SELECT 'outc', count(*), count(DISTINCT caseid) FROM faers_glp1.outc
UNION ALL SELECT 'indi', count(*), count(DISTINCT caseid) FROM faers_glp1.indi
UNION ALL SELECT 'ther', count(*), count(DISTINCT caseid) FROM faers_glp1.ther
UNION ALL SELECT 'rpsr', count(*), count(DISTINCT caseid) FROM faers_glp1.rpsr
ORDER BY 1;" 2>&1 | tee -a "$LOG"

if [ -n "$MISSING" ]; then
    log "INCOMPLETE: no marker for$MISSING. Re-run once the download is possible."
    exit 2
fi
