# Transformations

Living record of every transformation decision, written as the work happens.
The *documento explicativo* (apartado 5, max 5 pages) is drafted from this file.

Split of responsibilities:

| Stage | Does | Deliberately does NOT do |
|---|---|---|
| `02_load_staging.py` | Loads every column as `text` into `faers_raw`, one quarter at a time | Type anything, drop anything |
| `03_extract_glp1.sql` | Selects the GLP-1 `primaryid` set, projects columns into `faers_glp1` | Join, denormalise, deduplicate |
| Power Query | Dedup, anti-join, splits, typing, pivots, merges with `data/external` | — |
| Power BI model | Star schema, relationships, calendar, DAX | — |

The star schema is built in the model rather than in SQL on purpose: the
assignment grades *Modelado* on the model, so flattening it in SQL would hide
the work being assessed.

## 1. Staging (Python)

- **Everything is `text`.** FAERS dates are frequently partial (`20230000`,
  `20230500`); a typed `COPY` aborts on them. Typing happens in Power Query.
- **Headers are read per file, not hardcoded.** FAERS changes column layouts
  between quarters; the loader reports drift instead of silently misaligning.
- **Ragged lines are padded or truncated** to the header width and counted.
- **The deleted-cases file has no header.** Its first line is a single space,
  followed by one case id per line. Read through the normal header path it
  produced a column called `unnamed`, which made the downstream anti-join match
  nothing at all — with no error anywhere. It is now read as headerless with a
  fixed `caseid` column. Regression test: `tests/test_staging.py`.

## 2. Curation (SQL)

- Cases are selected by matching a single GLP-1 pattern (molecule names plus
  brand names) against **both** `prod_ai` and `drugname`.
  An earlier version tested each pattern against only its "natural" field —
  molecules against `prod_ai`, brands against `drugname`. That silently dropped
  real cases: reporters routinely type `SEMAGLUTIDE 7mg` or
  `Tirzepatide 7.5 mg SQ weekly` into `drugname` and leave `prod_ai` empty.
  Measured on 2025q4: **25,223 cases selected instead of 25,232** — 9 lost in a
  single quarter, compounding across 22. The pattern is now declared once in a
  CTE so the two checks cannot drift apart.
- **All drug rows of a selected case are kept**, not only the GLP-1 ones:
  concomitant medication is needed to reason about interactions.
- Every column is read as `to_jsonb(t) ->> 'name'` so that a column missing from
  one quarter yields NULL instead of aborting the load.
- The curated schema is **append-only and not row-idempotent**. One run per
  quarter is enforced by `state/*.done`.

## 3. Power Query

### 3.1 Deduplication — on `primaryid`, never on `caseid`

`primaryid` is documented by the FDA as *"a concatenated key of Case ID and Case
Version Number"* (`ASC_NTS.pdf`). A case revised across quarters therefore has
**several `primaryid`**, each carrying its own `reac`, `drug` and `outc` rows.

Deduplicating `demo` by `caseid` on max `caseversion` and then relating the fact
tables by `caseid` would keep the superseded version's reactions in the counts —
inflating the fact table with no error. So:

1. Group `demo` by `caseid`, keep the row with the highest `caseversion`.
2. That yields a set of **surviving `primaryid`**.
3. Every other table is filtered by inner join against that set.

`caseid` is used only for grouping versions and for the deleted-cases anti-join.

**Measured over the full 2021q1–2026q2 window:**

| Step | Rows |
|---|---|
| 1. `demo` rows loaded across 22 quarters | 351,600 |
| 2. Distinct `primaryid` | 351,596 |
| 3. Surviving after dedup (max `caseversion` per `caseid`) | 322,358 |
| 4. **Removed by deduplication** | **29,238** (8.3%) |
| 5. Of the survivors, also in `deleted_cases` | 414 |
| 6. **Final analysable cases** | **321,944** |

Two points worth stating in the documento explicativo:

- Step 4 is the figure that shows why deduplication is not optional: 29,238
  superseded case versions, each carrying its own reactions, would otherwise be
  counted alongside the version that replaced them.
- Steps 1→2 differ by 4 rows: `primaryid` 251404501, 251414261, 251414731 and
  251448321 each appear in **both** 2025q1 and 2025q2. That is the FDA
  republishing an unchanged case version in consecutive quarters, not a pipeline
  duplication — the coverage-by-quarter profile grows smoothly with no doubled
  quarter. Power Query still takes the `primaryid` set as distinct, so they
  collapse.

### 3.2 Anti-join against deleted cases

The FDA publishes withdrawn case ids per quarter. These are removed by anti-join
on `caseid` (the deleted-cases file carries no `primaryid`).

### 3.3 Combination products: splitting `prod_ai`

`prod_ai` separates the active ingredients of combination products with `\`
(e.g. `INSULIN GLARGINE\LIXISENATIDE` for Soliqua). Split by `\` so that the
GLP-1 component is matched on its own.

### 3.4 Principal molecule per case

A case has many drugs and many reactions; joining both explodes the counts (a
fan trap). To keep `dim_farmaco` a clean one-to-many, exactly one molecule is
chosen per case:

> Among the `drug` rows of a case whose `prod_ai` or `drugname` matches the GLP-1
> pattern, take the first by: `role_cod` tier (**PS**, then **SS**, then any
> remaining role), then **lowest `drug_seq`**, then `drugname` alphabetically.

The tie-break on `drug_seq` matters: a case can carry several PS drugs, and
without a deterministic rule two refreshes could assign different molecules to
the same case. The case keeps its original `role_cod` as a switchable dimension.

**Three tiers, not two.** Stopping at PS and SS leaves **43,988 cases (12.5%)**
with no molecule at all, because the GLP-1 was only ever reported as concomitant,
interacting or not administered:

| | Cases |
|---|---|
| GLP-1 as PS or SS | 307,608 |
| **GLP-1 only as C / I / DN** | **43,988 (12.5%)** |
| Any role — every case resolves | 351,596 |

Those 43,988 would otherwise surface as a blank slice in every `dim_farmaco`
legend. The third tier resolves them; filtering `role_cod` to PS/SS restores
strict attribution in one slicer.

**Limitations:** a case reporting two GLP-1 agonists is attributed to one of
them; and for the 12.5% resolved by the third tier the drug was *not* reported as
suspect, so those cases belong outside any attribution claim — they evidence
exposure, not suspicion.

Combination products still carry the backslash at this point —
`INSULIN GLARGINE\LIXISENATIDE` (Soliqua), `INSULIN DEGLUDEC\LIRAGLUTIDE`
(Xultophy) and `CYANOCOBALAMIN\SEMAGLUTIDE` (compounded semaglutide with B12,
105 cases) — which is exactly what the `prod_ai` split in §3.3 handles.

If this rule is moved to PostgreSQL for performance (see §3.11), the
implementation is `sql/05_principal_molecule.sql`, which encodes the same three
tiers.

### 3.5 Partial dates

`fda_dt` is the calendar key: it has no nulls, whereas `event_dt` is ~59% null.
Partial values (`YYYY0000`, `YYYYMM00`) are resolved to the first day of the
known period and flagged, so the imputation is visible rather than silent.

### 3.6 Age normalisation

`age` is meaningless without `age_cod`. Ages are converted to years using
`data/external/age_units.csv` (DEC/YR/MON/WK/DY/HR), then banded.

### 3.7 Pivoting outcomes

`outc` is one row per outcome code per case. It is pivoted to one column per
code (DE, LT, HO, DS, CA, RI, OT) so a case becomes a single row with boolean
flags — this is the "columnas dinámicas" requirement, and it makes the
seriousness measures straightforward.

### 3.8 Merges with `data/external`

Four lookups and one annotation table are merged in: `outcome_codes.csv`,
`role_codes.csv`, `age_units.csv`, `report_source_codes.csv`,
`reaction_category_map.csv`, plus `regulatory_milestones.csv` as the overlay on
the temporal page. This is the **second data origin** the assignment rewards.

## 3.9 Scope decisions taken from the loaded data

Three properties of the 321,944 analysable cases shape what the report may claim.

### The most frequent term is not an adverse reaction

`Incorrect dose administered` (35,360 cases) outranks `Nausea` (35,048), and
`Injection site pain` is third. By case:

| Case reports | Cases | Share |
|---|---|---|
| Clinical reaction only | 188,799 | 58.6% |
| Both clinical and product-use error | 77,279 | 24.0% |
| **Product-use error only — no adverse reaction at all** | **51,802** | **16.1%** |
| Non-informative terms only | 4,064 | 1.3% |

**One case in six reports no adverse reaction at all** — only dosing errors,
device problems or lack of efficacy. In a self-injected drug class, with
compounded semaglutide in the background, that is a safety finding in itself.

**16.1% is the final figure, and it is lower than earlier drafts for a reason
worth stating.** Successive versions read 23.0%, 25.1%, 27.0% and 27.1%; all of
them were inflated by a taxonomy error. Injection-site reactions were being
counted as "product use" alongside dosing errors, when a local injection-site
reaction is a **genuine adverse drug reaction** — the drug caused it. Once
injection-site terms are separated into their own clinical category, the
population of cases with no ADR at all is 51,802, not 87,257.

The figure remains conservative: the 6.0% of unclassified rows count as clinical,
so the true share can only be higher. This single number goes in the report, the
DAX measures and the documento explicativo. In a self-injected drug class, with compounded
semaglutide in the background, that is a safety finding in itself, not data
noise.

**Decision:** the clinical analysis excludes
`category = 'Product use and administration'` by default, applied as a
**page-level hidden filter** on the analysis pages. The excluded 23.0% is *not*
buried in a methods note: it gets its own visual on the executive summary and is
discussed as a finding.

### Seriousness needs a declared denominator

`outc` only has rows when a serious outcome exists. Absence means "no serious
outcome recorded", not "mild".

**Convention adopted:** `serious cases / all cases` — the usual one in FAERS
literature. The alternative (`serious / cases present in outc`) would restrict
the denominator and declare the rest unknown; it is named here so the reader
knows a choice was made rather than assumed.

**Coverage does not trend.** Per quarter, on the deduplicated set, it oscillates
between 19.3% and 36.7% with no direction (2021q1 27.6%, 2026q2 29.5%). An
earlier reading suggested a fall from 50% to 31.7%; that compared undeduplicated
2025q4 coverage against an all-versions figure for the whole window, which are
different quantities. **There is no decline to explain**, and no causal story
should be written for one.

**Who reports determines the rate.** Cross-sectionally the difference is large:

| `occp_cod` | Cases | % of total | With an outcome code |
|---|---|---|---|
| CN consumer | 223,135 | 69.2% | **22.3%** |
| (null) | 45,910 | 14.2% | 27.1% |
| MD physician | 24,899 | 7.7% | **68.9%** |
| HP health professional | 17,914 | 5.6% | 54.0% |
| PH pharmacist | 8,544 | 2.7% | 68.8% |
| LW lawyer | 1,956 | 0.6% | **99.0%** |

A physician report is three times more likely to carry an outcome code than a
consumer report, and 69.2% of cases come from consumers — so the headline
seriousness rate is driven by **who reports**, not by the drug. `LW` at 99.0% is
pure selection effect: litigation-sourced reports are almost all serious-outcome,
and must not be read as a risk signal.

That said, the mix does **not** explain the quarter-to-quarter variation: the
Pearson correlation between consumer share and outcome coverage across the 22
quarters is **-0.071**, i.e. none. The cross-sectional effect is real; the
temporal one is not.

### `occp_cod` collapses in 2026 — analysis by occupation stops at 2025q4

| Quarter | `occp_cod` null | `rept_cod` null |
|---|---|---|
| 2025q2 | 1.5% | 0.0% |
| 2025q4 | 3.6% | 0.0% |
| 2026q1 | **24.1%** | 0.0% |
| 2026q2 | **87.0%** | 0.0% |

Verified as **source data, not a pipeline defect**: the column is present and
correctly named in 2026q2 staging; the same sparsity holds across all of FAERS
(117,782 of 422,459 rows), not just GLP-1 cases; `sex`, `age`, `occr_country`
and `rept_cod` show no 2026 cliff; and the initial-report share is flat (~87%,
mean case version 1.2-1.35) in both recent and settled quarters, so it is not
the window edge effect either.

**Consequence:** `rept_cod` is the reporter dimension key. `occp_cod` is a
secondary attribute with an explicit *Unknown* member, and **any analysis by
reporter occupation is valid only through 2025q4** — a limit that must appear
visibly in the report itself, not only in this document.

## 3.9b Restricting the fact tables without exhausting memory

Power Query **re-evaluates a query every time another query merges against it**;
it does not cache results. Merging `reac`, `outc` and `indi` against `demo_dedup`
therefore rebuilt that query's entire chain three times — including the
830,011-row `Table.Buffer` inside `drug_principal` — and drove an 8 GB machine
into paging with no completion.

The fix keeps every transformation but changes what they depend on:

- **`ids_validos`**: the same deduplication and deleted-case anti-join carrying
  only `primaryid`, `caseid`, `caseversion` — a 1.05M-cell buffer instead of
  4.15M, with no dependency on `drug`. The fact tables merge against this.
  It returns 321,944, matching `demo_dedup`, which doubles as a consistency check
  between the two. A `Remove Duplicates` on the final one-column list guards
  against the inverse failure: a repeated key would *multiply* `reac` rather than
  restrict it — higher numbers, no error.
- **Parallel loading disabled**, so peak memory is one evaluation rather than
  several concurrently.
- **One merge per apply**, saving between each.

Restricting the fact tables is not optional: `reac` carried 1,038,542 rows
against a correct 877,933, so every reaction count would have been inflated by
18% with nothing to signal it.

## 3.9c Indication: an attribute, not a third fact table

`indi` is keyed by `primaryid` + `indi_drug_seq`, and that sequence points at the
`drug_seq` of the drug the indication belongs to. Only the indication of the
**principal molecule** is of interest, not those of concomitant medications.
Filtering on the already-resolved `drug_seq` collapses 1,042,636 rows to 297,567,
and to **292,329** after one indication per case.

This removes a many-to-many relationship from the model and turns the
diabetes-versus-weight axis into a slicer on the case dimension.

**Tie-break for the 4,157 cases (1.4%) with more than one indication:** prefer any
real indication over "unknown", then alphabetical. Deterministic across refreshes,
and it keeps the informative value when a case carries both.

Grouped over all 321,944 cases: Indicación desconocida 149,057 · Diabetes 80,411 ·
Control de peso 54,858 · Sin indicación registrada 29,615 · Otra indicación 8,003.
The join back is **left outer**, or the 29,615 cases with no indication for the
principal molecule would be dropped.

## 3.10 Verification gates for the Power Query build

The transformations above are re-implemented in Power Query against the restored
database, so each has a figure it must reproduce. These come from SQL; if Power
Query disagrees, Power Query is wrong.

| Gate | Step | Expected |
|---|---|---|
| 1 | After deduplication on `caseid`, keeping max `caseversion` | **322,358** |
| 2 | After the anti-join against `deleted_cases` | **321,944** |

Gate 2 is gate 1 minus the 414 surviving cases present in the FDA's
withdrawn-case files. `deleted_cases` holds 114,962 rows over 113,391 distinct
`caseid`; a left-anti join does not fan out on duplicate right-side keys, so the
duplication does not affect the result.

Hitting both is itself evidence for the documento explicativo: it shows the
Power Query model reproduces exactly what the database says rather than
approximating it.

Two Power Query specifics break these gates silently rather than loudly:

- **Convert `caseversion` to a whole number before sorting.** Every column
  arrives from PostgreSQL as text, and a text sort places `"10"` before `"9"` —
  keeping the wrong version of every case that has more than nine.
- **Pin the sort with `Table.Buffer` before de-duplicating.** The source is a
  database, so Power Query tries to fold the steps into SQL, where an
  intermediate `ORDER BY` guarantees nothing and can be reorganised away.
  `Table.Buffer` forces local evaluation and breaks folding, which is what makes
  the ordering hold.

## 3.11 Where the principal-molecule rule runs

Resolving one molecule per case groups 1.76M `drug` rows. Power Query does that
locally; PostgreSQL does the same work in **2.0 seconds** (measured).

The rule starts in Power Query, for the transformation evidence. If a refresh
exceeds **five minutes** it moves to `sql/05_principal_molecule.sql`, written and
validated but deliberately **not applied**. Tolerating 20 minutes would be a 600×
penalty for evidence Power Query already supplies seven other ways —
deduplication, the anti-join, the `prod_ai` split, age normalisation, partial
dates, the `outc` pivot and five `data/external` merges — and the origin stays a
database either way.

## 3.12 Indication is a modelled dimension

`indi` covers **97.2%** of cases and carries what the drug was taken for: type 2
diabetes (66,718) against weight control (53,181) — the Ozempic/Wegovy split, and
the cross-dimension axis the report is built on. It is imported. `ther` (42.1%)
and `rpsr` (3.2%) are not modelled: neither sustains a dimension.

**56% of cases record "Product used for unknown indication"** (180,624). Shown as
its own category and never filtered away — that more than half of reports do not
state why the drug was being taken is itself a measure of spontaneous-reporting
quality, consistent with 69.2% of cases coming from consumers.

## 4. Provenance and limitations

- **Code lookups are not invented.** `outcome_codes.csv`, `role_codes.csv`,
  `age_units.csv` and `report_source_codes.csv` are transcribed from the FDA's
  own `ASC_NTS.pdf`, shipped inside every quarterly extract.
- **Regulatory dates are sourced, from one defined field.** Every row of
  `regulatory_milestones.csv` carries a `source_url` to its Drugs@FDA
  application page. The date is always the same field:

  > openFDA `drug/drugsfda` API → the `ORIG-1` submission with
  > `submission_status = AP` → field **`submission_status_date`** (the FDA
  > action date of record). For supplements, the corresponding `SUPPL` entry.

  Cross-checked against FDA press releases where one exists, and they agree:
  Zepbound `2023-11-08` vs "For Immediate Release: November 08, 2023"; Wegovy's
  cardiovascular indication `2024-03-08` vs "March 08, 2024". An earlier attempt
  to read the dates by scraping the approval-letter PDFs produced
  `November 6, 2023` for Zepbound — an extraction artefact, not a second FDA
  source, which is why the structured field is used instead of the PDFs.
  - *Still to add, deliberately absent until verified:* EMA authorisation dates,
    and the 2025 NAION labelling change. No verifiable URL, no row.
- **`reaction_category_map.csv` is NOT MedDRA.** It is a hand-built clinical
  grouping over the most frequent preferred terms. MedDRA's hierarchy is
  licensed and cannot be redistributed here, so no MedDRA level is reproduced
  and that terminology is not used. Consequence: the groupings are our editorial
  judgement and are not comparable with published MedDRA-based analyses.

  **How terms were assigned — and how far to trust it.** The map holds **6,116
  terms covering 94.0% of reaction rows** across **fourteen** categories, rolled
  up into three groups (`Reacción clínica`, `Error de uso del producto`,
  `No informativo / desenlace`). **59 terms carry a recorded clinical decision**
  and 6,057 are matched by ordered keyword rules, first match wins. The
  `asignacion` column records which is which; the rules are in
  `scripts/build_reaction_map.py`, so the map is reproducible rather than a
  one-off artefact.

  A rule-built taxonomy cannot be assumed correct, and auditing this one found
  defects rather than confirming it:

  - The cardiovascular rule matched `haemorrhage|bleeding` with no regard to
    site and had swept in vaginal, rectal, gastrointestinal and cerebral bleeds —
    140 terms, 3,721 rows, 12.6% of that category. Bleeding is now routed **by
    anatomical site** ahead of the cardiovascular rule.
  - `Nasopharyngitis` and `Urinary tract infection` sat in *Systemic* while
    sinusitis, bronchitis and pneumonia sat in *Infections* — 4,146 rows, enough
    to move that category by a third.
  - `Gastrointestinal hypomotility` was outside *Gastrointestinal motility*, the
    category that exists precisely to isolate the GLP-1 gastric-emptying
    mechanism.
  - Appetite terms were split across two categories. They are centrally
    regulated events, not gut events, and for GLP-1 they are the **intended
    effect** — counting them as gastrointestinal inflated that category by
    ~8,000 rows. They now form *Metabólica y del apetito*.
  - Outcomes and administrative noise (`No adverse event`, `Death`,
    `Hospitalisation`, `Condition aggravated`) were competing with *Nausea* in
    the reaction ranking. They are now *No informativo / desenlace*, flagged for
    exclusion rather than deleted. `Death` and `Hospitalisation` also arrive
    through the FAERS outcome field, so counting them as reactions
    double-counts them.
  - `Thrombocytopenia`, `Peripheral swelling`, `Oedema peripheral`, `Pallor` and
    `Cardiac operation` left Cardiovascular: a procedure is not an adverse event
    of the organ it is performed on. **Documented exception:** `Cholecystectomy`
    stays in *Hepatobiliar y pancreática*, because a cholecystectomy is a marker
    of biliary disease rather than a neutral procedure.
  - `Flushing` rejoined `Hot flush` in *Systemic*: a benign flush next to
    myocardial infarction dilutes a category meant to carry serious signal.

  **Validation is per category, not global.** An earlier review covered the 307
  terms carrying 80% of all rows, which validated Gastrointestinal well and left
  **Tiroidea at 0%** and Cardiovascular at 65%. The audit in
  `docs/reaction_category_review.md` is now organised per category, listing the
  terms covering 90% of each; the eight smaller categories — including every
  GLP-1 signal of interest — are covered at **100%**.

  The defensible description of this method is *keyword rules, audited per
  category and hand-reviewed by term* — not *automatically assigned*. The 6.0%
  matching no rule surface as **Sin clasificar**, shown as its own category
  rather than hidden.

  It carries **two levels**, because 17 categories make an unreadable legend but
  a useful detail axis:
  - `category` — 8 values, used in legends and on the executive page
  - `category_detail` — the 17 original values, used on the detail page and in
    drillthrough

  The 8 keep every clinically interesting signal as its own slice and collapse
  only the background: `Gastrointestinal`, `Gastrointestinal motility`,
  `Pancreatobiliary`, `Thyroid`, `Ophthalmic`, `Neuropsychiatric`,
  `Systemic and other`, `Product use and administration`.

  **Two groupings are deliberate editorial choices and should be defended as
  such.** `Gastrointestinal motility` is split out from `Gastrointestinal`
  because gastroparesis, ileus, intestinal obstruction and aspiration are the
  mechanism-specific signal under active regulatory scrutiny, whereas nausea and
  diarrhoea are the expected, labelled effects — merging them would bury the
  signal in the noise. `Ophthalmic` is kept separate, rather than folded into a
  general bucket, because it isolates the NAION terms (optic ischaemic
  neuropathy and related), a signal that only emerged recently.

- **`is_signal_of_interest` is our own selection.** The flag marks the terms this
  study treats as GLP-1 safety signals, chosen from the published literature and
  regulatory attention around these molecules. It is **not** an FDA designation,
  not a regulatory classification, and carries no official status — it is an
  analytical convenience for filtering the report, and any conclusion drawn from
  it is ours, not the agency's.
- **Window edge effect.** The 2021q1–2026q2 window truncates case versions at
  both ends: a case whose latest version lands in 2026q3 appears here in a
  superseded version, and one opened before 2021q1 arrives incomplete.
  Unavoidable given a fixed window; noted so the counts at the extremes are read
  with that in mind.
- **FAERS counts reports, not patients, and is not denominated.** Report volume
  tracks prescribing and media attention as much as risk. No incidence or causal
  claim can be made from these data — only relative reporting patterns.
