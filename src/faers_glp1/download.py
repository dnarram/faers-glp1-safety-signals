"""Download and extract FAERS/AEMS quarterly ASCII data extracts.

The FDA publishes one ZIP per quarter. The URL casing of the quarter token is
NOT consistent across quarters (some use 'q1', some 'Q1'), so every candidate is
tried before a quarter is declared missing. A quarter that does not exist yet
answers with HTTP 500 rather than 404, so no status code is treated as special.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import zipfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TypedDict
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "https://fis.fda.gov/content/Exports"
QUARTER_RE = re.compile(r"^(\d{4})[qQ]([1-4])$")
USER_AGENT = "Mozilla/5.0 (compatible; faers-loader/1.0)"
MANIFEST_NAME = "_download_manifest.csv"
MANIFEST_FIELDS = ["quarter", "url", "zip_bytes", "files", "status"]


class ManifestRow(TypedDict):
    """One line of the provenance record kept in _download_manifest.csv."""

    quarter: str
    url: str
    zip_bytes: int
    files: int
    status: str


def parse_quarter(token: str) -> tuple[int, int]:
    match = QUARTER_RE.match(token.strip())
    if not match:
        raise argparse.ArgumentTypeError(f"Invalid quarter: {token!r} (expected e.g. 2021q1)")
    return int(match.group(1)), int(match.group(2))


def quarter_range(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    if start > end:
        raise SystemExit("--start must not be later than --end")
    out: list[tuple[int, int]] = []
    year, q = start
    while (year, q) <= end:
        out.append((year, q))
        year, q = (year + 1, 1) if q == 4 else (year, q + 1)
    return out


def candidate_urls(year: int, q: int) -> list[str]:
    """Both casings, most likely first."""
    return [
        f"{BASE_URL}/faers_ascii_{year}q{q}.zip",
        f"{BASE_URL}/faers_ascii_{year}Q{q}.zip",
    ]


def update_manifest(out_dir: Path, rows: Iterable[Mapping[str, object]]) -> Path:
    """Merge `rows` into the manifest, keyed by quarter.

    The driver invokes this script once per quarter, so the manifest must
    accumulate across runs. Writing it with mode 'w' would leave a single row
    for the last quarter, destroying the provenance record the assignment asks
    for. Merging (rather than blindly appending) also keeps a retried quarter
    from producing a duplicate line.
    """
    manifest_path = out_dir / MANIFEST_NAME
    merged: dict[str, dict[str, object]] = {}

    if manifest_path.exists():
        with manifest_path.open(newline="", encoding="utf-8") as handle:
            for existing in csv.DictReader(handle):
                merged[existing["quarter"]] = dict(existing)

    for row in rows:
        quarter = str(row["quarter"])
        # A re-run that finds the quarter already on disk knows nothing about
        # where it came from. Letting that row replace the earlier one would
        # blank the URL -- the one thing this file exists to record.
        if (
            row.get("status") == "already extracted"
            and quarter in merged
            and merged[quarter].get("url")
        ):
            continue
        merged[quarter] = dict(row)

    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        # csv defaults to \r\n. This file is committed, so CRLF would leave the
        # working tree dirty after every run once the line-ending hook
        # normalises it back to LF.
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS, lineterminator="\n")
        writer.writeheader()
        for quarter in sorted(merged):
            writer.writerow(merged[quarter])

    return manifest_path


def download(url: str, dest: Path) -> bool:
    try:
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=120) as response, dest.open("wb") as handle:
            total = 0
            while chunk := response.read(1 << 20):
                handle.write(chunk)
                total += len(chunk)
                print(f"\r    {total / 1e6:8.1f} MB", end="", flush=True)
        print()
        return True
    except HTTPError as error:
        # A quarter that has not been published yet answers 500, not 404.
        if error.code not in (404, 500):
            print(f"\n    HTTP {error.code} on {url}")
        return False
    except URLError as error:
        print(f"\n    Network error on {url}: {error.reason}")
        return False


def fetch_quarter(year: int, q: int, out_dir: Path, keep_zip: bool) -> ManifestRow:
    label = f"{year}q{q}"
    target_dir = out_dir / label
    # Extraction goes to a sibling and is renamed once complete. A directory
    # under the quarter's final name is the only thing the next run trusts, so
    # it must never exist half-written: an interrupted extractall() used to
    # leave a partial directory that the next run reported as "already
    # extracted" and loaded as a truncated quarter.
    partial_dir = out_dir / f"{label}.partial"
    zip_path = out_dir / f"faers_ascii_{label}.zip"
    row: ManifestRow = {
        "quarter": label,
        "url": "",
        "zip_bytes": 0,
        "files": 0,
        "status": "",
    }

    if partial_dir.exists():
        print(f"[{label}] removing an interrupted extraction")
        shutil.rmtree(partial_dir)

    if target_dir.exists() and any(target_dir.rglob("*.txt")):
        row["files"] = len(list(target_dir.rglob("*.txt")))
        row["status"] = "already extracted"
        print(f"[{label}] already extracted ({row['files']} txt files)")
        return row

    print(f"[{label}] downloading")
    for url in candidate_urls(year, q):
        if download(url, zip_path):
            row["url"] = url
            break
    else:
        row["status"] = "not found"
        print(f"[{label}] NOT FOUND - check the FDA listing page manually")
        zip_path.unlink(missing_ok=True)
        return row

    row["zip_bytes"] = zip_path.stat().st_size
    try:
        with zipfile.ZipFile(zip_path) as archive:
            if archive.testzip() is not None:
                raise zipfile.BadZipFile("CRC check failed")
            archive.extractall(partial_dir)
    except zipfile.BadZipFile as error:
        shutil.rmtree(partial_dir, ignore_errors=True)
        row["status"] = f"corrupt zip: {error}"
        print(f"[{label}] CORRUPT: {error}")
        return row

    if target_dir.exists():
        # Only reachable with no .txt inside (see the check above): an empty
        # leftover, safe to replace.
        shutil.rmtree(target_dir)
    partial_dir.rename(target_dir)

    row["files"] = len(list(target_dir.rglob("*.txt")))
    row["status"] = "ok"
    if not keep_zip:
        zip_path.unlink(missing_ok=True)
    print(f"[{label}] ok - {row['files']} txt files extracted")
    return row


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=parse_quarter, required=True, help="e.g. 2021q1")
    parser.add_argument("--end", type=parse_quarter, required=True, help="e.g. 2025q4")
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    parser.add_argument(
        "--keep-zip", action="store_true", help="Do not delete the ZIP after extraction"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    quarters = quarter_range(args.start, args.end)
    print(f"{len(quarters)} quarters requested -> {args.out.resolve()}\n")

    manifest = [fetch_quarter(year, q, args.out, args.keep_zip) for year, q in quarters]
    manifest_path = update_manifest(args.out, manifest)

    missing = [row["quarter"] for row in manifest if row["status"] == "not found"]
    total_files = sum(row["files"] for row in manifest)
    print(f"\nManifest: {manifest_path}")
    print(f"Extracted {total_files} txt files across {len(quarters)} quarters")
    if missing:
        print(f"MISSING quarters: {', '.join(missing)}")
        return 1
    return 0
