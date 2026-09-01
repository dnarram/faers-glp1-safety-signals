#!/usr/bin/env bash
#
# run_pipeline.sh - downloads, stages, filters and purges FAERS one quarter at
# a time. Peak disk usage stays at roughly one quarter instead of the ~60 GB the
# full window would need.
#
# Safe to interrupt: every finished quarter leaves a marker in state/, and a new
# run skips what is already done.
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
        log "$Q : not available for download, skipping"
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
