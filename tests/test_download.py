"""Tests for the download step, including the manifest-accumulation regression."""

from __future__ import annotations

import argparse
import csv
import zipfile

import pytest

from faers_glp1 import download as download_module
from faers_glp1.download import (
    build_parser,
    candidate_urls,
    fetch_quarter,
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


def test_manifest_keeps_the_url_when_a_rerun_finds_the_quarter_on_disk(tmp_path):
    """Regression: an "already extracted" row used to overwrite the URL with ''."""
    update_manifest(tmp_path, [_row("2021q1", status="ok")])
    update_manifest(
        tmp_path,
        [
            {
                "quarter": "2021q1",
                "url": "",
                "zip_bytes": 0,
                "files": 8,
                "status": "already extracted",
            }
        ],
    )

    rows = _rows(tmp_path / "_download_manifest.csv")
    assert rows[0]["url"] == "https://example.invalid/2021q1.zip"
    assert rows[0]["status"] == "ok"


# --- extraction is all-or-nothing --------------------------------------------


def _fake_download(payload):
    def fake(url, dest):
        with zipfile.ZipFile(dest, "w") as archive:
            for name, text in payload.items():
                archive.writestr(name, text)
        return True

    return fake


def test_extraction_lands_under_the_final_name_only_when_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(
        download_module, "download", _fake_download({"ASCII/DEMO21Q1.txt": "a$b\n1$2\n"})
    )
    row = fetch_quarter(2021, 1, tmp_path, keep_zip=False)

    assert row["status"] == "ok"
    assert row["files"] == 1
    assert (tmp_path / "2021q1" / "ASCII" / "DEMO21Q1.txt").exists()
    assert not (tmp_path / "2021q1.partial").exists()


def test_interrupted_extraction_is_not_mistaken_for_a_finished_quarter(tmp_path, monkeypatch):
    """Regression: a half-written directory used to be reported "already extracted"."""
    monkeypatch.setattr(
        download_module, "download", _fake_download({"ASCII/DEMO21Q1.txt": "a$b\n1$2\n"})
    )

    def interrupted(self, path=None, members=None, pwd=None):
        (path / "ASCII").mkdir(parents=True)
        (path / "ASCII" / "DEMO21Q1.txt").write_text("a$b\n", encoding="latin-1")
        raise KeyboardInterrupt

    with monkeypatch.context() as patched:
        patched.setattr(zipfile.ZipFile, "extractall", interrupted)
        with pytest.raises(KeyboardInterrupt):
            fetch_quarter(2021, 1, tmp_path, keep_zip=True)

    assert not (tmp_path / "2021q1").exists(), "nothing may exist under the final name"
    assert (tmp_path / "2021q1.partial").exists()

    row = fetch_quarter(2021, 1, tmp_path, keep_zip=False)
    assert row["status"] == "ok", "the next run must extract again, not trust the leftover"
    assert not (tmp_path / "2021q1.partial").exists()
    assert (tmp_path / "2021q1" / "ASCII" / "DEMO21Q1.txt").read_text(encoding="latin-1") == (
        "a$b\n1$2\n"
    )


# --- frozen CLI contract -----------------------------------------------------


def test_cli_accepts_documented_flags():
    args = build_parser().parse_args(
        ["--start", "2021q1", "--end", "2026q2", "--out", "data/raw", "--keep-zip"]
    )
    assert args.start == (2021, 1)
    assert args.end == (2026, 2)
    assert str(args.out) == "data/raw"
    assert args.keep_zip is True
