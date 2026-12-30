"""Offline tests for the figure harness.

None of these touch the database. That is the point: the layer that caught the
reporter-occupation population error needed no connection, only the observation
that a column of case counts must sum to its own population.
"""

from __future__ import annotations

import pytest

from faers_glp1 import figures as F


def test_manifest_loads_and_ids_are_unique():
    figs, meta = F.load_manifest(F.project_root() / "docs" / "figures.toml")
    assert figs
    assert len({f.id for f in figs}) == len(figs)
    assert "locales" in meta


def test_every_figure_has_a_derivation():
    """The rule that makes an invented figure impossible to ship."""
    figs, _ = F.load_manifest(F.project_root() / "docs" / "figures.toml")
    assert [f.id for f in figs if not f.has_derivation] == []


def test_every_appears_in_path_exists():
    root = F.project_root()
    figs, _ = F.load_manifest(root / "docs" / "figures.toml")
    missing = [
        (f.id, doc) for f in figs for doc in f.appears_in if not (root / doc.split("#")[0]).exists()
    ]
    assert missing == []


def test_manifest_rejects_a_figure_with_no_derivation(tmp_path):
    path = tmp_path / "figures.toml"
    path.write_text('[[figure]]\nid = "x"\nvalue = 1\n', encoding="utf-8")
    with pytest.raises(F.ManifestError, match="no derivation"):
        F.load_manifest(path)


def test_manifest_rejects_write_sql(tmp_path):
    path = tmp_path / "figures.toml"
    path.write_text('[[figure]]\nid = "x"\nvalue = 1\nsql = "DROP TABLE demo"\n', encoding="utf-8")
    with pytest.raises(F.ManifestError, match="read-only"):
        F.load_manifest(path)


def test_manifest_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "figures.toml"
    path.write_text(
        '[[figure]]\nid = "x"\nvalue = 1\nsql = "SELECT 1"\n'
        '[[figure]]\nid = "x"\nvalue = 2\nsql = "SELECT 2"\n',
        encoding="utf-8",
    )
    with pytest.raises(F.ManifestError, match="duplicate"):
        F.load_manifest(path)


@pytest.mark.parametrize(
    ("raw", "locale", "expected"),
    [
        ("321,944", "en", 321944.0),
        ("321.944", "es", 321944.0),
        ("1.065", "es", 1065.0),
        ("1.065", "en", 1.065),
        ("16.1%", "en", 0.161),
        ("16,1 %", "es", 0.161),
        ("5,85\u00d7", "es", 5.85),
        ("+46,2 %", "es", 0.462),
        ("2.73", "en", 2.73),
    ],
)
def test_parse_number_respects_locale(raw, locale, expected):
    assert F.parse_number(raw, locale) == pytest.approx(expected)


def test_expand_resolves_every_placeholder():
    out = F.expand("{analysable} SELECT count(*) FROM analysable")
    assert "{" not in out
    assert "NOT EXISTS" in out, "the population must use the NULL-safe anti-join"
    assert "NOT IN" not in out


def test_wrong_if_diagnoses_instead_of_just_failing():
    fig = F.Figure(
        id="cases.analysable",
        value=321944,
        sql="SELECT 1",
        wrong_if=[{"value": 322358, "means": "the join was Left Outer, not Left Anti"}],
    )
    res = F._compare(fig, 322358.0)
    assert not res.ok
    assert "Left Outer" in res.detail


def test_null_and_tolerance_semantics():
    fig = F.Figure(id="x", value=100, sql="SELECT 1")
    assert not F._compare(fig, None).ok, "NULL is a failure, not an absence"
    assert not F._compare(fig, 100.5).ok, "tolerance 0 means exact"
    loose = F.Figure(id="y", value=100, tolerance=1, sql="SELECT 1")
    assert F._compare(loose, 100.5).ok


def test_eval_expr_resolves_dotted_ids():
    values = {"a.b": 10.0, "c.d_2": 4.0}
    assert F.eval_expr("a.b - c.d_2", values) == 6.0
    with pytest.raises(KeyError):
        F.eval_expr("a.b + missing.one", values)


def test_eval_expr_refuses_non_arithmetic():
    with pytest.raises((ValueError, KeyError)):
        F.eval_expr("__import__('os').system('true')", {})


def test_identities_close_on_the_real_manifest():
    """The check that would have caught the pre-anti-join occupation table.

    It runs on the manifest's own declared values, so it needs no database: a
    set of figures that does not close arithmetically is wrong whatever the
    database says.
    """
    figs, _ = F.load_manifest(F.project_root() / "docs" / "figures.toml")
    values = {f.id: float(f.value) for f in figs}
    failures = [r for r in F.check_identities(values) if not r.ok]
    assert failures == [], [f"{r.figure_id}: {r.detail}" for r in failures]


def test_identity_catches_a_population_error():
    """A column summing to the pre-anti-join population must fail."""
    figs, _ = F.load_manifest(F.project_root() / "docs" / "figures.toml")
    values = {f.id: float(f.value) for f in figs}
    values["indication.unknown"] += 414  # as if computed before the anti-join
    failures = {r.figure_id for r in F.check_identities(values) if not r.ok}
    assert "indication.sums_to_population" in failures


def test_allowlist_explains_itself():
    assert F.is_allowlisted("#162B43") == "brand hex colour"
    assert F.is_allowlisted("2025q4") is not None
    assert F.is_allowlisted("321,944") is None, "a real figure must never be allowlisted"


def test_doc_scanner_finds_bold_and_table_figures():
    text = "| Cases | **321,944** |\nprose with 999999 in it\n"
    found = {raw for _, raw, _ in F.iter_doc_numbers(text, "en")}
    assert "321,944" in found
    assert "999999" not in found, "prose is out of scope by design"


def test_population_rule_holds_on_the_real_manifest():
    figs, _ = F.load_manifest(F.project_root() / "docs" / "figures.toml")
    failures = [r for r in F.check_populations(figs) if not r.ok]
    assert failures == [], [r.detail for r in failures]


def test_population_rule_rejects_a_share_across_populations():
    """The pre-anti-join table: a count over survivors divided by the analysable total."""
    figs = [
        F.Figure(id="occ.consumer", value=223135, population="survivors", sql="SELECT 1"),
        F.Figure(id="cases.analysable", value=321944, population="analysable", sql="SELECT 1"),
        F.Figure(
            id="occ.share",
            value=0.693,
            population="analysable",
            derived="occ.consumer / cases.analysable",
        ),
    ]
    failures = [r for r in F.check_populations(figs) if not r.ok]
    assert len(failures) == 1
    assert "survivors" in failures[0].detail


def test_population_rule_leaves_the_funnel_alone():
    """Differences between populations are what a funnel is."""
    figs = [
        F.Figure(id="cases.dedup", value=322358, population="survivors", sql="SELECT 1"),
        F.Figure(id="cases.analysable", value=321944, population="analysable", sql="SELECT 1"),
        F.Figure(
            id="cases.deleted",
            value=414,
            population="survivors",
            derived="cases.dedup - cases.analysable",
        ),
    ]
    assert F.check_populations(figs) == []


def test_claims_hold_on_the_real_manifest():
    root = F.project_root()
    figs, _ = F.load_manifest(root / "docs" / "figures.toml")
    stale = F.check_claims(figs, root)
    assert stale == [], [f"{r.figure_id}: {r.detail}" for r in stale]


def test_a_claim_goes_stale_when_the_document_drops_the_figure(tmp_path):
    (tmp_path / "doc.md").write_text("| Cases | **321,944** |\n", encoding="utf-8")
    kept = F.Figure(
        id="a", value=321944, sql="SELECT 1", written_as=["321,944"], appears_in=["doc.md"]
    )
    dropped = F.Figure(
        id="b", value=96574, sql="SELECT 1", written_as=["96,574"], appears_in=["doc.md"]
    )
    stale = F.check_claims([kept, dropped], tmp_path)
    assert [r.figure_id for r in stale] == ["claim.b"]
