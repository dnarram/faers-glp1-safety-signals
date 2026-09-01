"""Tests for the download step, including the manifest-accumulation regression."""

from __future__ import annotations

import argparse
import csv

import pytest

from faers_glp1.download import (
    build_parser,
    candidate_urls,
    parse_quarter,
    quarter_range,
    update_manifest,
)


@pytest.mark.parametrize(
    ("token", "expected"),
    [("2021q1", (2021, 1)), ("2026Q2", (2026, 2)), ("  2024q4  ", (2024, 4))],
)
def test_parse_quarter_accepts_both_casings(token, expected):
    assert parse_quarter(token) == expected


@pytest.mark.parametrize("token", ["2021q5", "21q1", "2021", "q1", "2021-q1", ""])
def test_parse_quarter_rejects_malformed(token):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_quarter(token)


def test_quarter_range_crosses_year_boundary():
    assert quarter_range((2021, 3), (2022, 2)) == [(2021, 3), (2021, 4), (2022, 1), (2022, 2)]


def test_quarter_range_single_quarter():
    assert quarter_range((2025, 4), (2025, 4)) == [(2025, 4)]


def test_quarter_range_full_window_is_22_quarters():
    assert len(quarter_range((2021, 1), (2026, 2))) == 22


def test_quarter_range_rejects_reversed():
    with pytest.raises(SystemExit):
        quarter_range((2026, 2), (2021, 1))


def test_candidate_urls_tries_both_casings():
    urls = candidate_urls(2025, 4)
    assert urls[0].endswith("faers_ascii_2025q4.zip")
    assert urls[1].endswith("faers_ascii_2025Q4.zip")


# --- manifest accumulation (regression: mode "w" kept only the last quarter) --


def _rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _row(quarter, status="ok"):
    return {
        "quarter": quarter,
        "url": f"https://example.invalid/{quarter}.zip",
        "zip_bytes": 1,
        "files": 8,
        "status": status,
    }


def test_manifest_accumulates_across_runs(tmp_path):
    """The driver calls the script once per quarter; the manifest must grow."""
    for quarter in ("2021q1", "2021q2", "2021q3"):
        update_manifest(tmp_path, [_row(quarter)])

    rows = _rows(tmp_path / "_download_manifest.csv")
    assert [r["quarter"] for r in rows] == ["2021q1", "2021q2", "2021q3"]


def test_manifest_full_window_keeps_22_rows(tmp_path):
    for year, q in quarter_range((2021, 1), (2026, 2)):
        update_manifest(tmp_path, [_row(f"{year}q{q}")])
    assert len(_rows(tmp_path / "_download_manifest.csv")) == 22


def test_manifest_retry_updates_in_place_without_duplicating(tmp_path):
    update_manifest(tmp_path, [_row("2021q1", status="not found")])
    update_manifest(tmp_path, [_row("2021q1", status="ok")])

    rows = _rows(tmp_path / "_download_manifest.csv")
    assert len(rows) == 1
    assert rows[0]["status"] == "ok"


def test_manifest_uses_lf_line_endings(tmp_path):
    """csv defaults to CRLF; this file is committed, so CRLF causes churn."""
    update_manifest(tmp_path, [_row("2021q1")])
    raw = (tmp_path / "_download_manifest.csv").read_bytes()
    assert b"\r\n" not in raw


# --- frozen CLI contract -----------------------------------------------------


def test_cli_accepts_documented_flags():
    args = build_parser().parse_args(
        ["--start", "2021q1", "--end", "2026q2", "--out", "data/raw", "--keep-zip"]
    )
    assert args.start == (2021, 1)
    assert args.end == (2026, 2)
    assert str(args.out) == "data/raw"
    assert args.keep_zip is True
