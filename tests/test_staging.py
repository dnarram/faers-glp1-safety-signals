"""Tests for the staging step, including the headerless-DELETE regression."""

from __future__ import annotations

from pathlib import Path

import pytest

from faers_glp1.staging import (
    build_parser,
    classify,
    collect,
    has_header,
    iter_rows,
    quarter_of,
    read_header,
    sanitize,
)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="latin-1")
    return path


# --- classify ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("DEMO25Q4.txt", "demo"),
        ("DRUG25Q4.txt", "drug"),
        ("REAC21Q1.txt", "reac"),
        ("OUTC21Q1.txt", "outc"),
        ("INDI21Q1.txt", "indi"),
        ("THER21Q1.txt", "ther"),
        ("RPSR21Q1.txt", "rpsr"),
        ("Readme.txt", None),
    ],
)
def test_classify_maps_ascii_files(tmp_path, name, expected):
    assert classify(_write(tmp_path / "ASCII" / name, "a$b\n")) == expected


def test_classify_detects_deleted_directory(tmp_path):
    path = _write(tmp_path / "Deleted" / "DELETE25Q4.txt", " \n123\n")
    assert classify(path) == "deleted_cases"


# --- quarter_of --------------------------------------------------------------


def test_quarter_of_reads_the_filename(tmp_path):
    assert quarter_of(_write(tmp_path / "ASCII" / "DEMO25Q4.txt", "x\n")) == "2025q4"


def test_quarter_of_falls_back_to_parent_directory(tmp_path):
    path = _write(tmp_path / "2021q3" / "Deleted" / "DELETE.txt", "x\n")
    assert quarter_of(path) == "2021q3"


def test_quarter_of_returns_unknown_when_absent(tmp_path):
    assert quarter_of(_write(tmp_path / "plain" / "DEMO.txt", "x\n")) == "unknown"


# --- sanitize ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("PRIMARYID", "primaryid"), (" Case Id ", "case_id"), ("a-b.c", "a_b_c"), ("   ", "unnamed")],
)
def test_sanitize(raw, expected):
    assert sanitize(raw) == expected


# --- the headerless DELETE file (regression for the dead anti-join) ----------
#
# The real file starts with a single space, then one case id per line. Reading
# that space as a header produced a column called "unnamed", so the downstream
# `j ->> 'caseid'` was NULL for every row and the anti-join removed nothing --
# with no error anywhere.

DELETE_FIXTURE = " \n10088013\n11913421\n12345678\n"


def test_deleted_cases_is_treated_as_headerless():
    assert has_header("deleted_cases") is False
    assert has_header("demo") is True


def test_deleted_cases_header_is_caseid_not_unnamed(tmp_path):
    path = _write(tmp_path / "Deleted" / "DELETE25Q4.txt", DELETE_FIXTURE)
    header = read_header(path, classify(path))
    assert header == ["caseid"]
    assert "unnamed" not in header


def test_deleted_cases_rows_are_case_ids(tmp_path):
    path = _write(tmp_path / "Deleted" / "DELETE25Q4.txt", DELETE_FIXTURE)
    table = classify(path)
    header = read_header(path, table)
    stats = {"rows": 0, "over": 0, "under": 0}

    rows = list(iter_rows(path, header, stats, skip_header=has_header(table)))

    # The leading blank line is dropped by the blank-line guard, not consumed
    # as a header, so every case id survives.
    assert rows == [["10088013"], ["11913421"], ["12345678"]]
    assert stats["rows"] == 3


# --- normal files still use their own header --------------------------------


def test_regular_file_reads_its_own_header(tmp_path):
    path = _write(tmp_path / "ASCII" / "DEMO25Q4.txt", "primaryid$caseid$sex\n1$2$M\n")
    assert read_header(path, "demo") == ["primaryid", "caseid", "sex"]


def test_iter_rows_skips_header_for_regular_files(tmp_path):
    path = _write(tmp_path / "ASCII" / "DEMO25Q4.txt", "primaryid$caseid$sex\n1$2$M\n")
    stats = {"rows": 0, "over": 0, "under": 0}
    assert list(iter_rows(path, ["primaryid", "caseid", "sex"], stats)) == [["1", "2", "M"]]


# --- ragged lines ------------------------------------------------------------


def test_iter_rows_truncates_and_pads_ragged_lines(tmp_path):
    path = _write(tmp_path / "ASCII" / "DEMO25Q4.txt", "a$b$c\n1$2$3$4\n5$6\n7$8$9\n")
    stats = {"rows": 0, "over": 0, "under": 0}

    rows = list(iter_rows(path, ["a", "b", "c"], stats))

    assert rows == [["1", "2", "3"], ["5", "6", None], ["7", "8", "9"]]
    assert stats == {"rows": 3, "over": 1, "under": 1}


def test_iter_rows_blanks_become_none(tmp_path):
    path = _write(tmp_path / "ASCII" / "DEMO25Q4.txt", "a$b\n1$   \n")
    stats = {"rows": 0, "over": 0, "under": 0}
    assert list(iter_rows(path, ["a", "b"], stats)) == [["1", None]]


# --- collect -----------------------------------------------------------------


def test_collect_groups_by_table(tmp_path):
    _write(tmp_path / "ASCII" / "DEMO25Q4.txt", "a\n")
    _write(tmp_path / "ASCII" / "DRUG25Q4.txt", "a\n")
    _write(tmp_path / "Deleted" / "DELETE25Q4.txt", " \n1\n")
    _write(tmp_path / "ASCII" / "ASC_NTS.txt", "a\n")

    files = collect(tmp_path)

    assert set(files) == {"demo", "drug", "deleted_cases"}


# --- frozen CLI contract -----------------------------------------------------


def test_cli_accepts_documented_flags():
    args = build_parser().parse_args(
        [
            "--src",
            "data/raw/2025q4",
            "--schema",
            "faers_raw",
            "--dsn",
            "postgresql://x",
            "--dry-run",
        ]
    )
    assert str(args.src) == "data/raw/2025q4"
    assert args.schema == "faers_raw"
    assert args.dsn == "postgresql://x"
    assert args.dry_run is True
