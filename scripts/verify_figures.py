#!/usr/bin/env python3
"""Check that every documented figure still comes out of the database.

Thin entry point. The logic lives in src/faers_glp1/figures.py so it can be
unit-tested without a database.

Usage:
    # No database needed: coverage + identities. This is the pre-commit hook.
    python scripts/verify_figures.py --offline

    # Everything, including the queries.
    export PGDSN="postgresql://user@localhost:5432/faers"
    python scripts/verify_figures.py --all

    # Only the figures a given build phase can have produced, or a subset by
    # id. Both query the database, like --all; add --offline to stay off it.
    python scripts/verify_figures.py --gate 7
    python scripts/verify_figures.py --only 'ror.*'

Exit codes are distinct on purpose, because "the number is wrong", "the docs
drifted" and "Postgres is down" need different responses:

    0  everything green
    1  a figure mismatched, an identity failed or a ratio mixed populations
       -- the number is wrong
    3  the manifest and the documents disagree: an `appears_in` names a
       document that is gone, or one that no longer carries the figure
    4  the database could not be reached -- environment, not correctness

What this does NOT do: it does not prove that every number in the documents is
in the manifest. The COVERAGE section lists the ones that are not, as advice;
it never fails the run. A figure enters the manifest because someone decided
it was load-bearing.
"""

from __future__ import annotations

import argparse
import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from faers_glp1 import figures as F


def _locale_for(doc: str, meta: dict) -> str:
    for pattern, loc in meta.get("locales", {}).items():
        if fnmatch.fnmatch(doc, pattern):
            return str(loc)
    return "en"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--all", action="store_true", help="every layer, including the queries")
    ap.add_argument("--offline", action="store_true", help="coverage + identities, no database")
    ap.add_argument("--gate", type=int, help="only figures this build phase can have produced")
    ap.add_argument("--only", help="glob over figure ids, e.g. 'ror.*'")
    ap.add_argument("--fail-fast", action="store_true")
    args = ap.parse_args()

    root = F.project_root()
    manifest = root / "docs" / "figures.toml"
    try:
        all_figures, meta = F.load_manifest(manifest)
    except F.ManifestError as exc:
        print(f"manifest error: {exc}", file=sys.stderr)
        return 3

    selected = all_figures
    if args.gate is not None:
        selected = [f for f in selected if f.gate <= args.gate]
    if args.only:
        selected = [f for f in selected if fnmatch.fnmatch(f.id, args.only)]

    values: dict[str, float] = {}
    results: list[F.Result] = []
    exit_code = 0

    # Offline, seed every figure with what the docs claim. A derivation then
    # checks that a published rounding is consistent with its published inputs
    # -- which is a real check, and the one that needs no database: if 16.1% does
    # not follow from 51,802 and 321,944, one of the three is wrong on the page
    # whatever PostgreSQL would have said.
    # --gate and --only select figures; they used to leave the run offline, so
    # the documented `--gate 7` issued no query and exited 0 whatever the
    # database held.
    wants_db = args.all or args.gate is not None or bool(args.only)
    offline_only = args.offline or not wants_db
    if offline_only:
        # Only the DB-backed figures are seeded. The derived ones must still be
        # computed, or the check would be comparing a value against itself.
        values.update({f.id: float(f.value) for f in all_figures if f.sql or f.computed})

    # --- DERIVE -------------------------------------------------------------
    conn = None
    if not offline_only:
        dsn = F.dsn_from_env()
        if not dsn:
            print("PGDSN is not set; use --offline to run the layers that need no database")
            return 4
        try:
            conn = F.connect(dsn)
        except Exception as exc:  # any driver error is an environment failure, not a wrong number
            print(f"cannot reach the database: {exc}", file=sys.stderr)
            return 4

    print(f"DERIVE   {len(selected)} figures")
    map_csv = root / "data/external/reaction_category_map.csv"
    cache: dict[str, dict[str, int]] = {}
    # Two passes: everything computable offline first, so that derived figures
    # can refer to results that a later SQL figure would otherwise not have set.
    for _ in range(2):
        for fig in selected:
            if fig.id in values:
                continue
            if offline_only and not (
                fig.derived or fig.file_rows or fig.file_distinct or fig.quarters_between
            ):
                continue  # needs the database; --all checks it
            res = F.evaluate_offline(fig, values, root)
            if res is None and conn is not None and fig.sql:
                res = F.run_sql(conn, fig, map_csv)
            elif res is None and conn is not None and fig.computed:
                res = F.run_computed(conn, fig, map_csv, cache)
            if res is None:
                continue
            results.append(res)
            if res.actual is not None:
                values[fig.id] = res.actual
            if not res.ok and args.fail_fast:
                break

    for res in results:
        mark = "PASS" if res.ok else "FAIL"
        value = f"{res.actual:,.4f}".rstrip("0").rstrip(".") if res.actual is not None else "-"
        print(f"  {mark}  {res.figure_id:42s} {value:>14s}")
        if not res.ok:
            print(f"        expected {res.expected:,}  ->  {res.detail}")
            exit_code = 1

    if offline_only:
        needs_db = [f for f in selected if f.sql or f.computed]
        print(f"  ..    {len(needs_db)} figures need the database (run with --all and PGDSN)")

    # --- IDENTITY -----------------------------------------------------------
    identities = F.check_identities(values)
    if identities:
        print(f"IDENTITY {len(identities)} checks")
        for res in identities:
            if res.actual is None and "missing figure" in res.detail:
                continue  # cannot be evaluated without the DB-backed figures
            mark = "PASS" if res.ok else "FAIL"
            print(f"  {mark}  {res.figure_id:42s} {res.detail or 'closes'}")
            if not res.ok:
                exit_code = 1

    # --- POPULATION ---------------------------------------------------------
    populations = F.check_populations(all_figures)
    print(f"POPULATION {len(populations)} ratios")
    for res in populations:
        if not res.ok:
            print(f"  FAIL  {res.figure_id:42s} {res.detail}")
            exit_code = max(exit_code, 1)
    if all(res.ok for res in populations):
        print("  PASS  every ratio divides figures of one population")

    # --- CLAIMS -------------------------------------------------------------
    stale_claims = F.check_claims(all_figures, root)
    print(f"CLAIMS   {sum(len(f.appears_in) for f in all_figures)} document references")
    for res in stale_claims:
        print(f"  STALE {res.figure_id:42s} {res.detail}")
        exit_code = max(exit_code, 3)
    if not stale_claims:
        print("  PASS  every referenced document still carries its figure")

    # --- COVERAGE -----------------------------------------------------------
    claimed = F.claimed_renderings(all_figures)
    unclaimed: list[tuple[str, int, str]] = []
    for doc in sorted({p for fig in all_figures for p in fig.appears_in}):
        path = root / doc.split("#")[0]
        if not path.exists():
            print(f"STALE    {doc} does not exist")
            exit_code = max(exit_code, 3)
            continue
        locale = _locale_for(doc, meta)
        for lineno, raw, _value in F.iter_doc_numbers(path.read_text(encoding="utf-8"), locale):
            if raw in claimed or F.is_allowlisted(raw):
                continue
            unclaimed.append((doc, lineno, raw))

    print(f"COVERAGE {len(claimed)} renderings claimed")
    if unclaimed:
        head = unclaimed[:15]
        for doc, lineno, raw in head:
            print(f"  UNCLAIMED  {doc}:{lineno}  {raw!r}")
        if len(unclaimed) > len(head):
            print(f"  ... and {len(unclaimed) - len(head)} more")
        # Advisory, not fatal: the docs carry far more prose numbers than
        # figures, and forcing every one into the manifest would produce an
        # allowlist nobody maintains. The anchor figures are what must close.
        print(f"  {len(unclaimed)} unclaimed numbers (advisory)")

    passed = sum(1 for r in results if r.ok)
    print(f"--------\n{passed}/{len(results)} derive · exit {exit_code}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
