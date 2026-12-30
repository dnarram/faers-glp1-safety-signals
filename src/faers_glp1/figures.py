"""Verify that every documented figure still comes out of the database.

The failure this exists to catch is the project's declared one: a wrong number
instead of an error. A mis-wired join, a filter that silently stopped applying,
a table computed against the wrong population -- none of those raise anything.
They produce a plausible number, and a plausible number survives review.

Four layers, and three of them need no database at all:

    DERIVE     does each declared figure still come out of PostgreSQL?
    COVERAGE   is every figure in the docs declared, or explicitly allowlisted?
    IDENTITY   do the declared figures close arithmetically against each other?
    STALE      does every entry still point at a document that exists?

IDENTITY is the cheapest and has already earned its keep: the reporter-occupation
table was computed before the deleted-case anti-join, and its case column summed
to 322,358 rather than 321,944. No query was needed to see that -- only the
observation that a column of counts must sum to its own population.
"""

from __future__ import annotations

import csv
import os
import re
import statistics
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# The canonical surviving-case set, quoted from sql/06_ids_validos.sql. It exists
# here once so that no figure can be computed against a different population by
# accident. NOT EXISTS, never NOT IN: the latter is NULL-unsafe and would return
# zero rows -- silently -- if a future quarter shipped a null caseid.
ANALYSABLE_CTE = """
WITH survivors AS (
    SELECT DISTINCT ON (caseid) primaryid, caseid
    FROM faers_glp1.demo
    ORDER BY caseid,
             nullif(regexp_replace(caseversion, '\\D', '', 'g'), '')::int DESC NULLS LAST
),
analysable AS (
    SELECT s.primaryid, s.caseid
    FROM survivors s
    WHERE NOT EXISTS (
        SELECT 1 FROM faers_glp1.deleted_cases d WHERE d.caseid = s.caseid
    )
)
"""

# The reaction map lives in a versioned CSV, not in the database, so the join
# happens here rather than in SQL. That is not a workaround: a verification tool
# that had to CREATE TEMP TABLE would need a writable session, and a writable
# session is exactly what a checker must not have.
#
# Unclassified terms count as clinical -- the declared conservative convention.
# It can only push cases *out* of "product-use only", which is why 16.1% is a
# floor. Grouping them separately instead yields 16.8%, with no error anywhere.
GROUP_ERROR = "Error de uso del producto"
GROUP_NONINFO = "No informativo / desenlace"

# Only SELECT reaches the database. The manifest is data, and data must not be
# able to mutate the schema it is checked against.
FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|create|alter|truncate|grant|revoke|copy|call|do)\b",
    re.IGNORECASE,
)

# Numbers that are not figures. Each entry says why, because an allowlist nobody
# can read is an allowlist nobody maintains.
ALLOWLIST: list[tuple[str, str]] = [
    (r"^#[0-9A-Fa-f]{3,8}$", "brand hex colour"),
    (r"^\d{4}-\d{2}-\d{2}$", "ISO date"),
    (r"^\d{4}[Qq]\d$", "quarter label"),
    (r"^\d{4}q\d$", "src_quarter value"),
    (r"^(NDA|BLA)\d+$", "FDA application number"),
    (r"^SUPPL-\d+$", "FDA submission number"),
    (r"^\d+(\.\d+)?px$", "design token"),
    (r"^\d+(\.\d+)?:1$", "contrast ratio"),
    (r"^1\.96$", "the 95% normal quantile, a constant of the method"),
    (r"^\d{1,2}$", "a bare one- or two-digit number is a count of sections, columns or steps"),
    (r"^0\.\d+$", "a bare decimal below one is a tolerance or a coefficient"),
]


class ManifestError(Exception):
    """The manifest itself is malformed. Distinct from a figure being wrong."""


@dataclass
class Figure:
    id: str
    value: float
    population: str = "none"
    tolerance: float = 0.0
    gate: int = 0
    sql: str | None = None
    derived: str | None = None
    computed: str | None = None
    file_rows: str | None = None
    file_distinct: list[str] | None = None
    quarters_between: list[str] | None = None
    written_as: list[str] = field(default_factory=list)
    appears_in: list[str] = field(default_factory=list)
    wrong_if: list[dict[str, Any]] = field(default_factory=list)

    @property
    def has_derivation(self) -> bool:
        return any(
            (
                self.sql,
                self.derived,
                self.computed,
                self.file_rows,
                self.file_distinct,
                self.quarters_between,
            )
        )


@dataclass
class Result:
    figure_id: str
    ok: bool
    expected: float
    actual: float | None = None
    detail: str = ""


def load_manifest(path: Path) -> tuple[list[Figure], dict[str, Any]]:
    """Parse figures.toml, refusing anything the checker could not act on."""
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    meta = raw.get("meta", {})
    figures: list[Figure] = []
    seen: set[str] = set()
    for entry in raw.get("figure", []):
        known = set(Figure.__dataclass_fields__)
        unknown = set(entry) - known
        if unknown:
            raise ManifestError(f"{entry.get('id', '?')}: unknown field(s) {sorted(unknown)}")
        fig = Figure(**entry)
        if fig.id in seen:
            raise ManifestError(f"duplicate figure id: {fig.id}")
        seen.add(fig.id)
        # The rule that makes an invented figure impossible to ship: a figure
        # with no derivation cannot be checked, so it is rejected outright
        # rather than quietly skipped.
        if not fig.has_derivation:
            raise ManifestError(f"{fig.id}: no derivation (needs sql, derived, computed or a file)")
        if fig.sql and FORBIDDEN_SQL.search(fig.sql):
            raise ManifestError(f"{fig.id}: sql is not read-only")
        figures.append(fig)
    if not figures:
        raise ManifestError("manifest declares no figures")
    return figures, meta


def expand(sql: str) -> str:
    """Resolve the population placeholders to the one canonical definition."""
    return sql.replace("{analysable}", ANALYSABLE_CTE.strip())


# Figure ids are dotted (`cases.analysable`, `year.2026_h1`) so that they read
# as names rather than as Python identifiers. That means a derived expression
# cannot be eval'd against a namespace -- the ids are substituted by value
# first, longest id first so that `cases.analysable` is not clipped by a
# hypothetical `cases.a`.
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+")


def eval_expr(expr: str, values: dict[str, float]) -> float:
    """Evaluate a derivation, resolving dotted figure ids to their values."""
    missing: list[str] = []

    def swap(match: re.Match[str]) -> str:
        name = match.group()
        if name not in values:
            missing.append(name)
            return "0"
        return repr(float(values[name]))

    resolved = _ID.sub(swap, expr)
    if missing:
        raise KeyError(", ".join(sorted(set(missing))))
    if not re.fullmatch(r"[-+*/(). 0-9e]+", resolved):
        raise ValueError(f"derivation is not arithmetic after substitution: {resolved!r}")
    # Safe by construction: every dotted id was substituted by a literal above
    # and the result was checked to contain nothing but arithmetic.
    return float(eval(resolved, {"__builtins__": {}}, {}))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def evaluate_offline(fig: Figure, values: dict[str, float], root: Path) -> Result | None:
    """Compute the figures that need no database. Returns None if this one does."""
    if fig.derived:
        try:
            actual = eval_expr(fig.derived, values)
        except (KeyError, ValueError, TypeError, ZeroDivisionError) as exc:
            return Result(fig.id, False, fig.value, None, f"needs {exc}")
        return _compare(fig, actual)
    if fig.file_rows:
        return _compare(fig, float(len(_read_csv(root / fig.file_rows))))
    if fig.file_distinct:
        path, column = fig.file_distinct
        rows = _read_csv(root / path)
        if column not in (rows[0] if rows else {}):
            return Result(fig.id, False, fig.value, None, f"no column {column!r} in {path}")
        return _compare(fig, float(len({r[column] for r in rows})))
    if fig.quarters_between:
        start, end = fig.quarters_between
        return _compare(fig, float(_quarter_gap(start, _resolve_quarter(end, root))))
    return None


def _resolve_quarter(token: str, root: Path) -> str:
    """A quarter literal, or a date read out of a versioned CSV."""
    if re.fullmatch(r"\d{4}Q\d", token):
        return token
    if token == "prac.review_started":
        rows = _read_csv(root / "data/external/prac_actions.csv")
        started = [r for r in rows if r["action_type"] == "review_started"]
        if not started:
            raise ManifestError("prac_actions.csv has no review_started row")
        y, m, _ = started[0]["action_date"].split("-")
        return f"{y}Q{(int(m) - 1) // 3 + 1}"
    raise ManifestError(f"cannot resolve quarter token {token!r}")


def _quarter_gap(a: str, b: str) -> int:
    def idx(q: str) -> int:
        y, n = q.upper().split("Q")
        return int(y) * 4 + int(n) - 1

    return idx(b) - idx(a)


def _compare(fig: Figure, actual: float | None) -> Result:
    if actual is None:
        return Result(fig.id, False, fig.value, None, "query returned NULL")
    for wrong in fig.wrong_if:
        if abs(actual - float(wrong["value"])) <= max(fig.tolerance, 1e-9):
            return Result(fig.id, False, fig.value, actual, str(wrong["means"]))
    ok = abs(actual - fig.value) <= fig.tolerance
    return Result(fig.id, ok, fig.value, actual, "" if ok else "mismatch")


def check_identities(values: dict[str, float]) -> list[Result]:
    """Arithmetic that must close regardless of what the database says.

    These are the checks that need no connection and catch a whole class of
    population errors: a column of case counts that does not sum to its own
    population was computed against a different one.
    """
    checks: list[tuple[str, str, float]] = [
        ("funnel.dedup", "cases.distinct_primaryid - cases.removed_by_dedup", 0.0),
        ("funnel.analysable", "cases.dedup - cases.deleted", 0.0),
        (
            "split.sums_to_population",
            "split.clinical_only + product_use.both + product_use.only + split.noninformative_only",
            0.0,
        ),
        (
            "indication.sums_to_population",
            "indication.unknown + indication.diabetes + indication.weight"
            " + indication.dysglycaemia + indication.other + indication.unrecorded",
            0.0,
        ),
        ("inclusion_exclusion", "product_use.error - product_use.both", 0.0),
    ]
    targets = {
        "funnel.dedup": "cases.dedup",
        "funnel.analysable": "cases.analysable",
        "split.sums_to_population": "cases.analysable",
        "indication.sums_to_population": "cases.analysable",
        "inclusion_exclusion": "product_use.only",
    }
    out: list[Result] = []
    for name, expr, tol in checks:
        try:
            actual = eval_expr(expr, values)
            expected = values[targets[name]]
        except (KeyError, ValueError) as exc:
            out.append(Result(name, False, 0.0, None, f"missing figure {exc}"))
            continue
        ok = abs(actual - expected) <= tol
        out.append(
            Result(name, ok, expected, actual, "" if ok else f"{actual:,.0f} != {expected:,.0f}")
        )
    return out


def check_populations(figures: list[Figure]) -> list[Result]:
    """A share may only be taken against a figure of the same population.

    This is the rule the manifest header promises. It applies to derivations
    that divide: a ratio of two counts taken over different case sets is the
    error that put a pre-anti-join table next to post-anti-join totals. Sums and
    differences are exempt on purpose -- the deduplication funnel subtracts one
    population from another by definition.
    """
    population = {fig.id: fig.population for fig in figures}
    out: list[Result] = []
    for fig in figures:
        if not fig.derived or "/" not in fig.derived:
            continue
        used = {name: population.get(name, "?") for name in _ID.findall(fig.derived)}
        distinct = set(used.values()) | {fig.population}
        ok = len(distinct) == 1
        detail = (
            ""
            if ok
            else "ratio mixes populations: "
            + ", ".join(f"{name} [{pop}]" for name, pop in sorted(used.items()))
            + f" -> {fig.id} [{fig.population}]"
        )
        out.append(Result(f"population.{fig.id}", ok, 1.0, float(len(distinct)), detail))
    return out


def check_claims(figures: list[Figure], root: Path) -> list[Result]:
    """Every `appears_in` must still carry one of the figure's renderings.

    Without this, `appears_in` was a one-way claim: a document could drop or
    change a number and the manifest would go on saying it was covered.
    """
    out: list[Result] = []
    texts: dict[str, str | None] = {}
    for fig in figures:
        for doc in fig.appears_in:
            name = doc.split("#")[0]
            if name not in texts:
                path = root / name
                texts[name] = path.read_text(encoding="utf-8") if path.exists() else None
            text = texts[name]
            if text is None:
                continue  # reported separately as a missing document
            if fig.written_as and not any(rendering in text for rendering in fig.written_as):
                out.append(
                    Result(
                        f"claim.{fig.id}",
                        False,
                        fig.value,
                        None,
                        f"{name} carries none of {fig.written_as}",
                    )
                )
    return out


def iter_doc_numbers(text: str, locale: str) -> Iterator[tuple[int, str, float]]:
    """Yield the load-bearing numbers of a document.

    A figure in this project is always inside a markdown table cell or a bold
    span -- that convention is what makes coverage tractable. Scanning every
    number in every file would produce hundreds of tokens and an allowlist
    nobody maintains.
    """
    # Consume dates, quarters and section references whole. Splitting
    # "2021-01-01" into three tokens produced most of the early noise, and a
    # scanner that cries wolf is a scanner that gets switched off.
    skip = re.compile(r"\d{4}-\d{2}-\d{2}|\d{4}[Qq]\d|\u00a7\s*[\d.]+[a-z]?|\d+\.\d+[a-z]\b")
    token = re.compile(r"[+\-\u2212]?\d[\d.,]*\s*(?:%|\u00d7)?")
    for lineno, line in enumerate(text.splitlines(), start=1):
        spans: list[str] = []
        if line.lstrip().startswith("|"):
            spans.extend(line.split("|"))
        spans.extend(re.findall(r"\*\*(.+?)\*\*", line))
        for span in spans:
            span = skip.sub(" ", span)
            for match in token.finditer(span):
                raw = match.group().strip()
                parsed = parse_number(raw, locale)
                if parsed is not None:
                    yield lineno, raw, parsed


def parse_number(raw: str, locale: str) -> float | None:
    """Read a figure under the document's own number convention.

    `1.065` is 1065 in a Spanish document and 1.065 in an English one. Guessing
    from the token alone is not possible, which is why locale is declared per
    file in the manifest rather than inferred.
    """
    # \u2212 is the typographic minus and \u00d7 the multiplication sign; both
    # appear in the documents ("+46,2 %", "5,85\u00d7") and neither is ASCII.
    text = raw.replace("\u2212", "-").replace("\u00d7", "").replace("%", "").strip()
    if not text or not re.search(r"\d", text):
        return None
    pct = "%" in raw
    text = text.replace(".", "").replace(",", ".") if locale == "es" else text.replace(",", "")
    try:
        value = float(text)
    except ValueError:
        return None
    return value / 100 if pct else value


def is_allowlisted(raw: str) -> str | None:
    for pattern, why in ALLOWLIST:
        if re.fullmatch(pattern, raw.strip()):
            return why
    return None


def claimed_renderings(figures: list[Figure]) -> set[str]:
    return {w.strip() for fig in figures for w in fig.written_as}


def connect(dsn: str) -> Any:
    """A read-only session with a timeout. Both are load-bearing.

    Read-only because the manifest is data. Timeout because a runaway figure
    query must fail rather than hang -- a hung gate is indistinguishable from a
    slow one, and that is how a gate gets skipped.
    """
    import psycopg

    conn = psycopg.connect(dsn, autocommit=True)
    with conn.cursor() as cur:
        cur.execute("SET default_transaction_read_only = on")
        cur.execute("SET statement_timeout = '180s'")
    return conn


def run_sql(conn: Any, fig: Figure, _map_csv: Path) -> Result:
    """Execute one figure's query, refusing every ambiguous shape.

    Zero rows is a failure, not an absence: "no data" and "zero cases" are
    different claims and only one of them is ever the right answer. A multi-row
    result for a scalar figure is a failure too -- it means the query is not
    asking what the figure says it asks.
    """
    assert fig.sql is not None
    with conn.cursor() as cur:
        cur.execute(expand(fig.sql))
        rows = cur.fetchall()
    if not rows:
        return Result(fig.id, False, fig.value, None, "query returned no rows")
    if len(rows) > 1 or len(rows[0]) > 1:
        return Result(fig.id, False, fig.value, None, f"ambiguous shape: {len(rows)} rows")
    raw = rows[0][0]
    return _compare(fig, None if raw is None else float(raw))


def case_groups(conn: Any, map_csv: Path) -> dict[str, int]:
    """Case counts by reaction group, joining the CSV map in Python.

    Streams one pass of distinct (primaryid, pt) and folds it into the four
    mutually-exclusive split buckets plus the two overlapping ones the
    inclusion-exclusion headline needs.
    """
    lookup = {r["pt"].strip().lower(): r["grupo_es"] for r in _read_csv(map_csv)}
    flags: dict[str, list[bool]] = {}
    with conn.cursor() as cur:
        cur.execute(
            expand(
                "{analysable} SELECT DISTINCT r.primaryid, r.pt "
                "FROM faers_glp1.reac r JOIN analysable a ON a.primaryid = r.primaryid"
            )
        )
        for pid, pt in cur:
            grupo = lookup.get((pt or "").strip().lower())
            state = flags.setdefault(pid, [False, False, False])
            if grupo == GROUP_ERROR:
                state[1] = True
            elif grupo == GROUP_NONINFO:
                state[2] = True
            else:
                state[0] = True  # mapped-clinical, or unmapped which counts as clinical
    out = dict.fromkeys(
        ("clinica", "error", "ambos", "solo_clinica", "solo_error", "solo_noinfo"), 0
    )
    for clinica, error, noinfo in flags.values():
        if clinica:
            out["clinica"] += 1
        if error:
            out["error"] += 1
        if clinica and error:
            out["ambos"] += 1
        elif clinica:
            out["solo_clinica"] += 1
        elif error:
            out["solo_error"] += 1
        elif noinfo:
            out["solo_noinfo"] += 1
    return out


def rows_by_category(conn: Any, map_csv: Path) -> dict[str, int]:
    """Reaction-row counts per category of the CSV map."""
    lookup = {r["pt"].strip().lower(): r["category_es"] for r in _read_csv(map_csv)}
    out: dict[str, int] = {}
    with conn.cursor() as cur:
        cur.execute(
            expand(
                "{analysable} SELECT r.pt, count(*) "
                "FROM faers_glp1.reac r JOIN analysable a ON a.primaryid = r.primaryid "
                "GROUP BY r.pt"
            )
        )
        for pt, n in cur:
            cat = lookup.get((pt or "").strip().lower())
            if cat:
                out[cat] = out.get(cat, 0) + int(n)
    return out


# The GLP-1 pattern and the principal-molecule tie-break, quoted from
# sql/05_principal_molecule.sql so the indication dimension resolves against the
# same molecule the report attributes the case to.
GLP1 = re.compile(
    r"SEMAGLUTIDE|LIRAGLUTIDE|DULAGLUTIDE|EXENATIDE|TIRZEPATIDE|LIXISENATIDE|ALBIGLUTIDE"
    r"|OZEMPIC|WEGOVY|RYBELSUS|VICTOZA|SAXENDA|TRULICITY|BYETTA|BYDUREON|MOUNJARO"
    r"|ZEPBOUND|ADLYXIN|LYXUMIA|SOLIQUA|XULTOPHY|TANZEUM|EPERZAN"
)
ROLE_TIER = {"PS": 0, "SS": 1}

# indi_pt -> grupo_indicacion, ordered, first match wins. The order is
# load-bearing at three points and transformations.md 3.9c explains each:
# hypoglycaemia must precede the glycaemia rules, dysglycaemia must precede the
# blood-glucose rule, and DIABET must precede dysglycaemia so that
# `Diabetic nephropathy` is diabetes rather than prediabetes.
INDICATION_RULES: list[tuple[str, str]] = [
    ("Indicación desconocida", r"UNKNOWN INDICATION"),
    ("Sin indicación registrada", r"HYPOGLYC"),
    ("Diabetes", r"DIABET"),
    (
        "Disglucemia / prediabetes",
        r"GLUCOSE TOLERANCE|IMPAIRED FASTING GLUCOSE|INSULIN RESISTANCE"
        r"|GLYCOSYLATED HAEMOGLOBIN|HBA1C|HYPERGLYC",
    ),
    ("Diabetes", r"BLOOD GLUCOSE|GLYCAEMI|GLYCEMI"),
    ("Control de peso", r"WEIGHT|OBESIT|OVERWEIGHT"),
]
_INDICATION = [(g, re.compile(p)) for g, p in INDICATION_RULES]
_UNKNOWN_INDI = re.compile(r"UNKNOWN INDICATION")


def _digits(value: str | None) -> int:
    found = re.sub(r"\D", "", value or "")
    return int(found) if found else 10**9


def indication_groups(conn: Any, _map_csv: Path) -> dict[str, int]:
    """Case counts per indication group, resolved the way the model resolves them.

    Two steps, both of which have their own tie-break: the principal molecule
    (role tier, then lowest drug_seq, then drugname) and then the indication
    recorded at *that* molecule's drug_seq, preferring any real indication over
    "unknown" and breaking ties alphabetically. Both tie-breaks exist so the
    result is deterministic across refreshes.
    """
    best: dict[str, tuple[tuple[int, int, str], int]] = {}
    with conn.cursor() as cur:
        cur.execute(
            expand(
                "{analysable} SELECT g.primaryid, g.drug_seq, g.role_cod, g.drugname, g.prod_ai "
                "FROM faers_glp1.drug g JOIN analysable a ON a.primaryid = g.primaryid"
            )
        )
        for pid, seq, role, drugname, prod_ai in cur:
            if not (GLP1.search((prod_ai or "").upper()) or GLP1.search((drugname or "").upper())):
                continue
            key = (ROLE_TIER.get(role, 2), _digits(seq), drugname or "")
            if pid not in best or key < best[pid][0]:
                best[pid] = (key, _digits(seq))
    candidates: dict[str, list[str]] = {}
    with conn.cursor() as cur:
        cur.execute(
            expand(
                "{analysable} SELECT n.primaryid, n.indi_drug_seq, n.indi_pt "
                "FROM faers_glp1.indi n JOIN analysable a ON a.primaryid = n.primaryid"
            )
        )
        for pid, indi_seq, indi_pt in cur:
            chosen = best.get(pid)
            if chosen and _digits(indi_seq) == chosen[1]:
                candidates.setdefault(pid, []).append((indi_pt or "").strip())

    def classify(term: str) -> str:
        upper = term.upper()
        for grupo, pattern in _INDICATION:
            if pattern.search(upper):
                return grupo
        return "Otra indicación"

    out: dict[str, int] = {}
    for pid in best:
        terms = candidates.get(pid)
        if terms:
            terms.sort(key=lambda t: (bool(_UNKNOWN_INDI.search(t.upper())), t))
            grupo = classify(terms[0])
        else:
            grupo = "Sin indicación registrada"
        out[grupo] = out.get(grupo, 0) + 1
    return out


# The 11 classified clinical categories the baseline median runs over.
# `Sin clasificar` is deliberately absent: the Power Query merge gives unmatched
# terms grupo = "Reacción clínica", which is right for counting cases and wrong
# for a baseline. Including it moves every molecule's baseline and turns the
# published 5.85 into 5.75.
CLINICAL_CATEGORIES = [
    "Gastrointestinal",
    "Motilidad gastrointestinal",
    "Metabólica y del apetito",
    "Neuropsiquiátrica",
    "Reacción en el punto de inyección",
    "Infecciones",
    "Cardiovascular",
    "Hepatobiliar y pancreática",
    "Oftalmológica",
    "Tiroidea",
    "Sistémica y otras",
]

# The order is load-bearing and mirrors the Power Query step of the model, which
# tests semaglutide first. One principal drug row in the window names two
# molecules -- CYANOCOBALAMIN\SEMAGLUTIDE\TIRZEPATIDE, primaryid 266875171 --
# and with tirzepatide first this harness disagreed with the model by exactly
# that case (159,561 / 91,503 here against 159,560 / 91,504 in the report).
MOLECULE_PATTERNS = [
    ("Semaglutida", r"SEMAGLUTIDE|OZEMPIC|WEGOVY|RYBELSUS"),
    ("Tirzepatida", r"TIRZEPATIDE|MOUNJARO|ZEPBOUND"),
    ("Dulaglutida", r"DULAGLUTIDE|TRULICITY"),
    ("Liraglutida", r"LIRAGLUTIDE|VICTOZA|SAXENDA|XULTOPHY"),
    ("Exenatida", r"EXENATIDE|BYETTA|BYDUREON"),
    ("Lixisenatida", r"LIXISENATIDE|ADLYXIN|LYXUMIA|SOLIQUA"),
    ("Albiglutida", r"ALBIGLUTIDE|TANZEUM|EPERZAN"),
]
_MOLECULES = [(name, re.compile(pat)) for name, pat in MOLECULE_PATTERNS]

NAION_TERMS = {"optic ischaemic neuropathy", "optic nerve infarction", "optic neuropathy"}


def _principal_molecule(conn: Any) -> dict[str, str | None]:
    """One molecule per case: role tier, then lowest drug_seq, then drugname."""
    best: dict[str, tuple[tuple[int, int, str], str]] = {}
    with conn.cursor() as cur:
        cur.execute(
            expand(
                "{analysable} SELECT g.primaryid, g.drug_seq, g.role_cod, g.drugname, g.prod_ai "
                "FROM faers_glp1.drug g JOIN analysable a ON a.primaryid = g.primaryid"
            )
        )
        for pid, seq, role, drugname, prod_ai in cur:
            if not (GLP1.search((prod_ai or "").upper()) or GLP1.search((drugname or "").upper())):
                continue
            key = (ROLE_TIER.get(role, 2), _digits(seq), drugname or "")
            if pid not in best or key < best[pid][0]:
                # Both fields, concatenated, as the model does: reporters fill
                # them inconsistently and either can carry the molecule.
                best[pid] = (key, f"{prod_ai or ''} {drugname or ''}")
    out: dict[str, str | None] = {}
    for pid, (_key, raw) in best.items():
        upper = raw.upper()
        out[pid] = next((name for name, rx in _MOLECULES if rx.search(upper)), None)
    return out


def _ror(event: set[str], molecule: set[str], total: int) -> float | None:
    a = len(event & molecule)
    b = len(molecule) - a
    c = len(event) - a
    d = total - len(molecule) - c
    if a < 3 or min(b, c, d) <= 0:
        return None
    return (a / b) / (c / d)


def _reaction_sets(conn: Any, map_csv: Path) -> dict[str, set[str]]:
    lookup = {r["pt"].strip().lower(): r["category_es"] for r in _read_csv(map_csv)}
    sets: dict[str, set[str]] = {}
    with conn.cursor() as cur:
        cur.execute(
            expand(
                "{analysable} SELECT DISTINCT r.primaryid, r.pt "
                "FROM faers_glp1.reac r JOIN analysable a ON a.primaryid = r.primaryid"
            )
        )
        for pid, pt in cur:
            key = (pt or "").strip().lower()
            category = lookup.get(key, "Sin clasificar")
            sets.setdefault(category, set()).add(pid)
            if key in NAION_TERMS:
                sets.setdefault("NAION", set()).add(pid)
    return sets


def ror_baseline(conn: Any, map_csv: Path) -> dict[str, int]:
    """Median intra-class ROR per molecule over the 11 clinical categories."""
    molecules = _principal_molecule(conn)
    sets = _reaction_sets(conn, map_csv)
    total = len(molecules)
    out: dict[str, Any] = {}
    for name, _ in MOLECULE_PATTERNS:
        cohort = {pid for pid, mol in molecules.items() if mol == name}
        values = [
            r
            for category in CLINICAL_CATEGORIES
            if (r := _ror(sets.get(category, set()), cohort, total)) is not None
        ]
        if values:
            out[name] = statistics.median(values)
    return out


def ror_signal(conn: Any, map_csv: Path) -> dict[str, int]:
    """Raw intra-class ROR for a signal and molecule, keyed `SIGNAL|Molecule`."""
    molecules = _principal_molecule(conn)
    sets = _reaction_sets(conn, map_csv)
    total = len(molecules)
    out: dict[str, Any] = {}
    for signal in ("NAION", "Tiroidea"):
        for name, _ in MOLECULE_PATTERNS:
            cohort = {pid for pid, mol in molecules.items() if mol == name}
            value = _ror(sets.get(signal, set()), cohort, total)
            if value is not None:
                out[f"{signal}|{name}"] = value
    return out


COMPUTERS = {
    "case_groups": case_groups,
    "rows_by_category": rows_by_category,
    "indication_groups": indication_groups,
    "ror_baseline": ror_baseline,
    "ror_signal": ror_signal,
}


def run_computed(conn: Any, fig: Figure, map_csv: Path, cache: dict[str, dict[str, int]]) -> Result:
    """Resolve a figure whose derivation needs the CSV map joined in Python."""
    assert fig.computed is not None
    name, _, key = fig.computed.partition(":")
    if name not in COMPUTERS:
        return Result(fig.id, False, fig.value, None, f"unknown computation {name!r}")
    if name not in cache:
        cache[name] = COMPUTERS[name](conn, map_csv)
    table = cache[name]
    if key not in table:
        return Result(fig.id, False, fig.value, None, f"{name} produced no key {key!r}")
    return _compare(fig, float(table[key]))


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def dsn_from_env() -> str | None:
    return os.environ.get("PGDSN")
