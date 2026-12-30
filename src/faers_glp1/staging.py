"""Inventory and load FAERS/AEMS ASCII extracts into a PostgreSQL staging schema.

Every column is loaded as TEXT on purpose. FAERS date fields are frequently
partial (20230000, 20230500) and would abort a typed COPY; parsing belongs in
the curated layer, not in staging.

Column layouts are read from each file's own header rather than hardcoded, so
quarter-to-quarter schema drift is detected instead of silently corrupting the
load.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

ENCODING = "latin-1"
DELIMITER = "$"
QUARTER_RE = re.compile(r"(\d{2})[qQ]([1-4])", re.IGNORECASE)

# Filename prefix -> staging table name
TABLE_PREFIXES = {
    "DEMO": "demo",
    "DRUG": "drug",
    "REAC": "reac",
    "OUTC": "outc",
    "INDI": "indi",
    "THER": "ther",
    "RPSR": "rpsr",
}

DELETED_TABLE = "deleted_cases"
LAYOUT_LOG = "_layout_log"


def stale_tables(incoming: set[str]) -> list[str]:
    """Staging tables this run brings no file for, and must therefore drop.

    Staging holds one quarter at a time, but only the tables being reloaded
    were ever dropped. A quarter shipping without one of its files -- the
    deleted-case list is the likely one -- would leave the previous quarter's
    table in place, and sql/03 appends whatever it finds there: the previous
    quarter's rows, a second time, under this quarter's run.
    """
    known = set(TABLE_PREFIXES.values()) | {DELETED_TABLE}
    return sorted(known - incoming)


# The quarterly "deleted cases" file is the one extract with no header row: its
# first line is a single space, followed by one case id per line. Feeding it
# through the normal header path names the column "unnamed", which makes the
# downstream anti-join match nothing at all -- silently, with no error. Tables
# listed here are read as headerless with a fixed layout instead.
HEADERLESS_LAYOUTS = {DELETED_TABLE: ["caseid"]}


def classify(path: Path) -> str | None:
    """Map a file to its staging table, or None if it is not a data file."""
    if "delet" in str(path.parent).lower():
        return DELETED_TABLE
    prefix = path.stem[:4].upper()
    return TABLE_PREFIXES.get(prefix)


def quarter_of(path: Path) -> str:
    match = QUARTER_RE.search(path.stem)
    if match:
        return f"20{match.group(1)}q{match.group(2)}"
    match = QUARTER_RE.search(path.parent.name) or QUARTER_RE.search(str(path))
    return f"20{match.group(1)}q{match.group(2)}" if match else "unknown"


def sanitize(name: str) -> str:
    cleaned = re.sub(r"[^0-9a-z_]", "_", name.strip().lower())
    return cleaned or "unnamed"


def has_header(table: str | None) -> bool:
    """False for the extracts that ship without a header row."""
    return table not in HEADERLESS_LAYOUTS


def read_header(path: Path, table: str | None = None) -> list[str]:
    """Column names for a file: from its own header, or a fixed layout."""
    if table in HEADERLESS_LAYOUTS:
        return list(HEADERLESS_LAYOUTS[table])
    with path.open(encoding=ENCODING, errors="replace") as handle:
        first = handle.readline()
    return [sanitize(col) for col in first.rstrip("\r\n").split(DELIMITER)]


def iter_rows(
    path: Path,
    header: list[str],
    stats: dict[str, int],
    *,
    skip_header: bool = True,
) -> Iterator[list[str | None]]:
    """Yield one row at a time. Ragged lines are padded or cut and counted.

    This is a generator on purpose: a single quarterly DRUG file holds millions
    of rows, and materialising it in a list exhausts RAM on a 16 GB machine.
    Counters land in `stats` ('rows', 'over', 'under').
    """
    width = len(header)
    with path.open(encoding=ENCODING, errors="replace", newline="") as handle:
        reader = csv.reader(handle, delimiter=DELIMITER, quoting=csv.QUOTE_NONE)
        if skip_header:
            next(reader, None)
        for fields in reader:
            if not fields or (len(fields) == 1 and not fields[0].strip()):
                continue
            if len(fields) > width:
                stats["over"] += 1
                fields = fields[:width]
            elif len(fields) < width:
                stats["under"] += 1
                fields = fields + [""] * (width - len(fields))
            stats["rows"] += 1
            yield [value.strip() or None for value in fields]


def layout_signature(header: list[str]) -> str:
    """Stable text form of a table's column layout, for cross-quarter comparison."""
    return ",".join(header)


def find_drift(rows: Iterable[tuple[str, str, str]]) -> dict[str, dict[str, list[str]]]:
    """Tables whose layout is not identical across quarters.

    `rows` are (table_name, src_quarter, signature). Returns only the tables with
    more than one distinct signature, mapping signature -> quarters that used it.
    """
    by_table: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for table, quarter, signature in rows:
        by_table[table][signature].append(quarter)
    return {
        table: {sig: sorted(qs) for sig, qs in sigs.items()}
        for table, sigs in by_table.items()
        if len(sigs) > 1
    }


def collect(src: Path) -> dict[str, list[Path]]:
    files: dict[str, list[Path]] = defaultdict(list)
    for path in sorted(src.rglob("*.txt")):
        table = classify(path)
        if table:
            files[table].append(path)
    return files


def inventory(files: dict[str, list[Path]]) -> dict[str, list[str]]:
    """Print a per-table report and return the union of columns per table."""
    union: dict[str, list[str]] = {}
    grand_total = 0

    for table, paths in sorted(files.items()):
        layouts: dict[tuple[str, ...], list[str]] = defaultdict(list)
        total = over_total = under_total = 0
        columns: list[str] = []

        print(f"\n=== {table} ({len(paths)} files) ===")
        for path in paths:
            header = read_header(path, table)
            stats = {"rows": 0, "over": 0, "under": 0}
            for _ in iter_rows(path, header, stats, skip_header=has_header(table)):
                pass
            layouts[tuple(header)].append(quarter_of(path))
            total += stats["rows"]
            over_total += stats["over"]
            under_total += stats["under"]
            for col in header:
                if col not in columns:
                    columns.append(col)

        union[table] = columns
        grand_total += total
        print(f"  rows: {total:,}   columns (union): {len(columns)}")
        # Column names, not just the count: a wrong name is the failure mode
        # that produces silently empty joins downstream, and the count alone
        # cannot reveal it.
        print(f"  columns: {', '.join(columns)}")
        if over_total or under_total:
            print(f"  ragged lines: {over_total:,} too long, {under_total:,} too short")
        if len(layouts) > 1:
            print(f"  SCHEMA DRIFT - {len(layouts)} distinct layouts:")
            for layout, quarters in layouts.items():
                span = f"{quarters[0]}..{quarters[-1]}" if len(quarters) > 1 else quarters[0]
                print(f"    [{len(layout)} cols] {span}")
        else:
            # One quarter per run, so this only ever compares files within
            # this run. Cross-quarter drift is caught by the layout log.
            print("  layout: single layout in this run")

    print(f"\nTOTAL rows across all tables: {grand_total:,}")
    return union


def load(files: dict[str, list[Path]], union: dict[str, list[str]], schema: str, dsn: str) -> None:
    try:
        import psycopg
    except ImportError:
        raise SystemExit("psycopg is required to load. Install with: uv sync --extra dev") from None

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')

            # Survives the per-table DROP below, because it is not one of the
            # FAERS tables. This is what makes cross-quarter drift detectable:
            # the driver loads one quarter per run, so inventory() only ever
            # sees a single layout and can never flag a rename on its own.
            cur.execute(
                f'CREATE TABLE IF NOT EXISTS "{schema}"."{LAYOUT_LOG}" ('
                " table_name text not null, src_quarter text not null,"
                " signature text not null, loaded_at timestamptz default now(),"
                " PRIMARY KEY (table_name, src_quarter))"
            )

            for stale in stale_tables(set(files)):
                cur.execute(f'DROP TABLE IF EXISTS "{schema}"."{stale}"')

            for table, paths in sorted(files.items()):
                columns = union[table]
                col_ddl = ", ".join(f'"{col}" text' for col in columns)
                cur.execute(f'DROP TABLE IF EXISTS "{schema}"."{table}"')
                cur.execute(
                    f'CREATE TABLE "{schema}"."{table}" ({col_ddl}, src_quarter text not null)'
                )

                target = ", ".join(f'"{col}"' for col in columns) + ', "src_quarter"'
                loaded = 0
                for path in paths:
                    header = read_header(path, table)
                    index = {col: pos for pos, col in enumerate(header)}
                    quarter = quarter_of(path)
                    stats = {"rows": 0, "over": 0, "under": 0}
                    copy_sql = f'COPY "{schema}"."{table}" ({target}) FROM STDIN'
                    with cur.copy(copy_sql) as copy:
                        for row in iter_rows(path, header, stats, skip_header=has_header(table)):
                            aligned: list[Any] = [
                                row[index[col]] if col in index else None for col in columns
                            ]
                            copy.write_row([*aligned, quarter])
                    loaded += stats["rows"]
                    print(f"  {table} <- {path.name} ({stats['rows']:,})")

                    cur.execute(
                        f'INSERT INTO "{schema}"."{LAYOUT_LOG}"'
                        " (table_name, src_quarter, signature) VALUES (%s, %s, %s)"
                        " ON CONFLICT (table_name, src_quarter)"
                        " DO UPDATE SET signature = excluded.signature,"
                        " loaded_at = now()",
                        (table, quarter, layout_signature(header)),
                    )

                if "primaryid" in columns:
                    cur.execute(f'CREATE INDEX ON "{schema}"."{table}" ("primaryid")')
                if "caseid" in columns:
                    cur.execute(f'CREATE INDEX ON "{schema}"."{table}" ("caseid")')
                print(f"{table}: {loaded:,} rows loaded")

            report_drift(cur, schema)
        conn.commit()
    print("\nStaging load complete.")


def report_drift(cur: Any, schema: str) -> dict[str, dict[str, list[str]]]:
    """Compare every quarter loaded so far and print any layout that changed."""
    cur.execute(f'SELECT table_name, src_quarter, signature FROM "{schema}"."{LAYOUT_LOG}"')
    drift = find_drift(cur.fetchall())
    if not drift:
        print("\nLayout check: identical across every quarter loaded so far.")
        return drift
    print("\n*** LAYOUT DRIFT ACROSS QUARTERS ***")
    for table, signatures in sorted(drift.items()):
        print(f"  {table}:")
        shared = set.intersection(*(set(sig.split(",")) for sig in signatures))
        for signature, quarters in signatures.items():
            span = f"{quarters[0]}..{quarters[-1]}" if len(quarters) > 1 else quarters[0]
            unique = [col for col in signature.split(",") if col not in shared]
            detail = f"  only here: {', '.join(unique)}" if unique else ""
            print(f"    [{len(signature.split(','))} cols] {span}{detail}")
        print("    A renamed column yields silent NULLs downstream. Check before use.")
    return drift


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=Path("data/raw"))
    parser.add_argument("--schema", default="faers_raw")
    parser.add_argument("--dsn", default=os.environ.get("PGDSN", ""))
    parser.add_argument("--dry-run", action="store_true", help="Inventory only, no database")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if not args.src.exists():
        raise SystemExit(f"Source directory not found: {args.src}")

    files = collect(args.src)
    if not files:
        raise SystemExit(f"No FAERS .txt files found under {args.src}")

    union = inventory(files)

    if args.dry_run:
        print("\nDry run - nothing written to the database.")
        return 0
    if not args.dsn:
        raise SystemExit("No DSN. Set PGDSN or pass --dsn.")

    load(files, union, args.schema, args.dsn)
    return 0
