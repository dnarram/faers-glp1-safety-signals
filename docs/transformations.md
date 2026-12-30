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
  *What that sentence does and does not cover:* the cross-quarter comparison
  (`faers_raw._layout_log`) was added after the 22-quarter load of 2026-09-01,
  so it never ran on the data this project uses, and it only prints — it cannot
  stop a load. What protected that load is the per-file header read together
  with `to_jsonb(t) ->> 'name'` in step 03. Checked afterwards: no column the
  model reads is entirely NULL in any of the 22 quarters.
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
  collapse **in `demo` only**. Their fact rows were loaded with both quarters and
  stay doubled — 17 `reac` rows, 23 `drug`, 4 `indi`, 3 `outc`. They are part
  of the repeated rows declared in §3.8c and no case count sees them.

### 3.2 Anti-join against deleted cases

The FDA publishes withdrawn case ids per quarter. These are removed by anti-join
on `caseid` (the deleted-cases file carries no `primaryid`).

### 3.3 Combination products: splitting `prod_ai`

`prod_ai` separates the active ingredients of combination products with `\`
(e.g. `INSULIN GLARGINE\LIXISENATIDE` for Soliqua). **The model does not split
it.** It looks for the molecule and brand names inside `prod_ai` and `drugname`
concatenated (`Text.Contains`), which finds the GLP-1 component of a combination
without splitting anything.

The names are tested in a fixed order, semaglutide first. That order decides
exactly one case: primaryid 266875171, whose principal row is the compounded
`CYANOCOBALAMIN\SEMAGLUTIDE\TIRZEPATIDE`, counts as semaglutide. The figure
harness tests the names in the same order, so both agree on every case.

### 3.4 Principal molecule per case

A case has many drugs and many reactions; joining both explodes the counts (a
fan trap). To keep `dim_molecula` a clean one-to-many, exactly one molecule is
chosen per case:

> Among the `drug` rows of a case whose `prod_ai` or `drugname` matches the GLP-1
> pattern, take the first by: `role_cod` tier (**PS**, then **SS**, then any
> remaining role), then **lowest `drug_seq`**.

The tie-break on `drug_seq` matters: a case can carry several PS drugs, and
without a deterministic rule two refreshes could assign different molecules to
the same case. The case keeps its original `role_cod` as a switchable dimension.

A third key, `drugname`, exists in `sql/05` and in the figure harness but not in
the model. It changes nothing: 7,213 analysable cases do tie on tier and
`drug_seq`, always between rows of the same product (FDA multi-row regimens),
never between two different molecules.

**Three tiers, not two.** Stopping at PS and SS leaves **43,988 case versions
(12.5% of the 351,596 loaded)** with no molecule at all, because the GLP-1 was only ever reported as concomitant,
interacting or not administered:

| | Cases |
|---|---|
| GLP-1 as PS or SS | 307,608 |
| **GLP-1 only as C / I / DN** | **43,988 (12.5%)** |
| Any role — every case resolves | 351,596 |

Those three rows count **case versions**, before deduplication. Over the
**321,944 analysable cases** the split is 286,116 as PS or SS and **35,828
(11.1%)** only as C / I / DN — the figure to use next to any other in this file.

Those cases would otherwise surface as a blank slice in every `dim_molecula`
legend. The third tier resolves them; filtering `role_cod` to PS/SS restores
strict attribution in one slicer.

**Limitations:** a case reporting two GLP-1 agonists is attributed to one of
them; and for the 11.1% of analysable cases resolved by the third tier the drug was *not* reported as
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

`fda_dt` is the calendar key: it has no nulls, whereas `event_dt` is 57.5% null
(measured over the 321,944 analysable cases).
It also has no partial values: none of the 351,600 loaded rows is anything but
eight digits, and none carries a `00` month or day. The model therefore parses
it directly and imputes nothing. Partial dates (`YYYY0000`, `YYYYMM00`) are a
property of `event_dt`, which the model does not use.

### 3.6 Age normalisation

`age` is meaningless without `age_cod`. Ages are converted to years using
`data/external/age_units.csv` (DEC/YR/MON/WK/DY/HR), then banded.

**Known defect: the band is wrong for 3,276 cases (1.0%).** The query that reads `age_units.csv` types `years_factor` as a
whole number under the machine's Spanish locale, so `0.0833333333` (a month)
became 833,333,333. Every age given in months, weeks, days or hours was
multiplied by an absurd factor, exceeded the 120-year sanity cap and landed in
`Sin edad`. Ages in years and decades — 193,292 of the 196,573 cases with a
numeric age — are right.

| `age_cod` | Cases | Band in the model | Should be |
|---|---|---|---|
| YR, DEC | 193,305 | correct | — |
| MON, WK, DY, HR | 3,281 | `Sin edad` in 3,277 | 0-17: 73 · 18-39: 92 · 40-64: 1,266 · 65+: 1,845 |

Nothing in the report uses age, so no published figure moves. The fix is one
line in the `age_units` query — read the factor as a decimal with an explicit
culture, as `dim_sensibilidad` already does:

```
Table.TransformColumnTypes(#"Encabezados promovidos", {{"years_factor", type number}}, "en-US")
```

It needs a refresh of `fact_caso`, which is the heaviest query of the model, so
it has not been applied. Until it is, `grupo_edad` and `edad_anios` must not be
used; both are hidden in the model. Same family as every other defect in this
file: a plausible value (`Sin edad`), no error.

### 3.7 Pivoting outcomes

`outc` is one row per outcome code per case. It is pivoted to one column per
code (DE, LT, HO, DS, CA, RI, OT) so a case becomes a single row with boolean
flags — this is the "columnas dinámicas" requirement, and it makes the
seriousness measures straightforward.

### 3.8 Merges with `data/external`

Twelve of the thirteen files in `data/external` are read by the model:

- as dimensions: `dim_molecula.csv`, `dim_indicacion.csv`, `country_iso.csv`
  (`dim_pais`), `report_type_codes.csv` (`dim_notificador`),
  `occupation_codes.csv` (`dim_ocupacion`), `role_codes.csv` (`dim_rol`);
- merged into a query: `reaction_category_map.csv` (into `dim_reaccion`),
  `age_units.csv` (into `fact_caso`), `outcome_codes.csv` (loaded as a query,
  not used by any step that reaches the model);
- as disconnected annotation tables: `regulatory_milestones.csv`,
  `prac_actions.csv`, `deteccion_sensibilidad.csv`.

`report_source_codes.csv` is **not** read: it decodes `rpsr`, which is not
imported. This is the **second data origin** the assignment rewards.

### 3.8b The reaction merge has to fill its own nulls

`reaction_category_map.csv` covers 94.0% of reaction rows. The 2,281 terms that
match no rule are **not in the file at all**, so the merge leaves them null — and
what happens to those nulls decides the report's headline figure:

| Unmatched terms grouped as | `Casos con ADR clínica` | `% solo error de producto` |
|---|---|---|
| `Reacción clínica` (**the declared convention**) | **266,078** | **16.1%** |
| their own group, or left null | 256,478 | 16.8% |

Neither reading raises an error. The report simply shows a different number.

**Gate.** After merging, replace nulls with `categoria = "Sin clasificar"` and
`grupo = "Reacción clínica"`, then confirm in the editor that `grupo` has **no
nulls at all** before applying. Counting what cannot be classified as clinical is
the conservative direction: it can only push cases *out* of "product-use error
only", which is why 16.1% is a floor.

Worth stating because the two are easy to confuse: unmatched terms are **6.0% of
reaction rows but 12.5% of cases** (40,266 of 321,944). Row share is the wrong
one to quote next to a visual that counts cases.

### 3.8c `reac` repeats some (primaryid, pt) pairs

**5,951 pairs occur more than once**, so 6,645 of the 877,933 reaction rows —
0.76% — are exact duplicates of a term already recorded for that case, leaving
**871,288** distinct pairs.

`Reacciones` keeps `COUNTROWS`, and stays **877,933**: it is the FAERS row count
and the figure the restore gate checks against. The duplication is declared
rather than removed because its blast radius is one number. Every case measure
counts with `DISTINCTCOUNT(fact_reaccion[primaryid])` or `COUNTROWS(fact_caso)`
and is unaffected; the only measures that see the duplicates are `Reacciones` and
`Reacciones por caso` (2.73 over rows, 2.71 over distinct pairs).

## 3.9 Scope decisions taken from the loaded data

Three properties of the 321,944 analysable cases shape what the report may claim.

### The most frequent term is not an adverse reaction

`Incorrect dose administered` (35,356 cases) outranks `Nausea` (35,022), and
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

The figure remains conservative: the unclassified terms count as clinical (see
the gate in §3.8b), so the true share can only be higher. 16.1% is a floor, not
an estimate.

**One figure, one definition.** 16.1% means *cases carrying a product-use error
and no clinical reaction at all*. Earlier drafts of this file used the same
number for a second, different quantity — the share of reaction volume the
hidden filter removes — and the two are not comparable. Only the first is the
finding; it is the only one that appears in the report, the DAX measures and the
documento explicativo. If the excluded volume is mentioned at all, it is named
differently and marked as a matter of method.

**Decision:** the ranking of reaction terms excludes `grupo = 'Error de uso del
producto'` by default, applied as a hidden filter **at visual level**. The report
has six pages — 0 Portada · 1 Resumen · 2 Ruido · 3 Señal · 4 Contexto ·
5 Detalle — and this is where each hidden filter sits in the report as built:

| Page | Hidden filters | Why |
|---|---|---|
| 1 Resumen | visual level only: the year on the year-on-year KPI; each scatter carries its signal definition and the five molecules with volume | the KPIs are computed by measures that set their own filters |
| **2 Ruido** | **visual level only**: the top-10 carries `grupo = "Reacción clínica"`, `categoria ≠ "Sin clasificar"` and a Top N; the reporter chart is capped at 2025Q4 | the noise *is* the object of study here; a bookmark pair swaps the top-10 for its unfiltered twin, which is what makes the hidden filter locatable |
| **3 Señal** | **page level**: the five molecules with volume. Visual level: NAION terms and semaglutide on the detection curve | lixisenatide and albiglutide leave almost every cell not evaluable; they stay inside the class comparator because `ROR intra-clase` clears `dim_molecula` |
| 4 Contexto | visual level only: milestones inside the window, complete years, 2026 | every measure on the page counts cases, which a reaction filter does not reach |
| 5 Detalle | none — it is the drillthrough target | maximum granularity, nothing hidden |

**The group filter is deliberately not a page filter anywhere.** The plan was to
put it at page level on pages 3 and 4. On page 4 it would have been decorative —
nothing there counts reactions. On page 3 it was worse than decorative: it
intersected with the term lists inside the signal measures and removed
*Intentional overdose* (a product-use error by this taxonomy) from the
suicidality signal — **1,814 cases instead of 1,881**, four cells of the matrix
off by up to 0.07, no error. It shipped to two review builds before the
exported PDF was reconciled against the data. Details and the before/after
table are in `dax_measures.md`; `docs/figures.toml` now carries the figure with
1,814 named as a wrong value.

The excluded volume is never buried in a methods note: **it is the headline of
page 2**, discussed as a finding.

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

**Who reports determines the rate.** Cross-sectionally the difference is large.
**Population: the 321,944 analysable cases** — the same denominator as every other
figure in this file:

| `occp_cod` | Cases | % of 321,944 | With an outcome code |
|---|---|---|---|
| CN consumer | 222,930 | 69.2% | **22.3%** |
| (null) | 45,896 | 14.3% | 27.1% |
| MD physician | 24,836 | 7.7% | **68.8%** |
| HP health professional | 17,810 | 5.5% | 53.8% |
| PH pharmacist | 8,526 | 2.6% | 68.8% |
| LW lawyer | 1,946 | 0.6% | **99.0%** |
| **Total** | **321,944** | 100% | |

A physician report is three times more likely to carry an outcome code than a
consumer report, and 69.2% of cases come from consumers — so the headline
seriousness rate is driven by **who reports**, not by the drug. `LW` at 99.0% is
pure selection effect: litigation-sourced reports are almost all serious-outcome,
and must not be read as a risk signal.

**An earlier version of this table was computed before the deleted-case
anti-join**: its case column summed to 322,358 — Gate 1, not Gate 2 — so it
carried the 414 cases the FDA had withdrawn. The shares barely moved, because the
414 distribute roughly proportionally: the consumer share was 69.2% then and is
69.2% now. **The counts were wrong and the share was right by compensation**,
which is precisely the failure mode this project treats as dangerous — it looked
correct. Every population in this file now names itself in the table header.

**A second population exists and is not interchangeable with this one.** Analysis
by `occp_cod` is only valid through 2025Q4 (below), and within that capped window
of **253,841 cases** the consumer share is **80.9%**, not 69.2% — because the
2026 quarters are 87% null on this field and those nulls sit outside the capped
set. Any visual restricted to 2025Q4 carries **253,841** in its header:

| `occp_cod` | Cases | % of 253,841 | With an outcome code |
|---|---|---|---|
| CN consumer | 205,289 | **80.9%** | 21.9% |
| MD physician | 20,244 | 8.0% | 67.3% |
| HP health professional | 16,774 | 6.6% | 53.8% |
| PH pharmacist | 6,920 | 2.7% | 65.2% |
| (null) | 3,842 | 1.5% | 50.6% |
| LW lawyer | 772 | 0.3% | 98.2% |
| **Total** | **253,841** | 100% | |

The report quotes the **full-window 69.2%**, because it is the population of
every other figure and one denominator is worth more than the more striking
number. The 80.9% appears only inside the capped visual, with its denominator in
the header.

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

The join back is **left outer**, or the 29,615 cases with no indication for the
principal molecule would be dropped.

**The `indi_pt` → `grupo_indicacion` rule, written down.** This was the one
transformation in the project with a figure but no definition, which is why its
numbers could not be reproduced. Applied in order over the 635 distinct
indication terms of the principal molecule, **first match wins**, on
`upper(indi_pt)`:

| # | Group | Matches |
|---|---|---|
| 1 | `Indicación desconocida` | `UNKNOWN INDICATION` |
| 2 | `Sin indicación registrada` | `HYPOGLYC` |
| 3 | `Diabetes` | `DIABET` |
| 4 | `Disglucemia / prediabetes` | `GLUCOSE TOLERANCE`, `IMPAIRED FASTING GLUCOSE`, `INSULIN RESISTANCE`, `GLYCOSYLATED HAEMOGLOBIN`, `HBA1C`, `HYPERGLYC` |
| 5 | `Diabetes` | `BLOOD GLUCOSE`, `GLYCAEMI`, `GLYCEMI` |
| 6 | `Control de peso` | `WEIGHT`, `OBESIT`, `OVERWEIGHT` |
| 7 | `Otra indicación` | anything else |
| — | `Sin indicación registrada` | no `indi` row at the principal molecule's `drug_seq` |

Order carries meaning at three points. Rule 2 precedes the glycaemia rules or
`Hypoglycaemia` would be read as diabetes through `GLYCAEMI`. Rule 4 precedes
rule 5 for the same reason with `Hyperglycaemia`. Rule 3 precedes rule 4 so that
`Diabetic nephropathy` is diabetes rather than dysglycaemia.

### The six groups — the unit is CASES, not rows

This is the only version of this table. It goes to the report, to
`data/external/dim_indicacion.csv` and to the documento explicativo. A case is
assigned exactly one group, from its tie-broken indication term, so the column
sums to the full case count.

| Group | Cases | Share |
|---|---|---|
| Indicación desconocida | 149,057 | 46.3% |
| Diabetes | **76,698** | 23.8% |
| Control de peso | **54,858** | 17.0% |
| Sin indicación registrada | 29,660 | 9.2% |
| **Disglucemia / prediabetes** | **5,895** | **1.8%** |
| Otra indicación | 5,776 | 1.8% |
| **Total** | **321,944** | 100% |

Row counts are a different quantity and are not interchangeable with these:
`Glucose tolerance impaired` is 4,015 rows but 3,916 cases, because a case can
carry the same term more than once.

### Why prediabetes is its own group

`Glucose tolerance impaired`, `Insulin resistance`, raised `Glycosylated
haemoglobin` and `Hyperglycaemia` are **not diabetes**: impaired glucose
tolerance is a distinct diagnostic category, insulin resistance is a metabolic
state that also appears in obesity and polycystic ovary syndrome, and the other
two are a laboratory finding and a sign. Calling them diabetes in a
pharmacovigilance study *of antidiabetics* is the kind of imprecision a
clinically trained marker notices.

Folding them into `Otra indicación` would hide them just as effectively. Those
5,895 cases are **GLP-1 use outside both approved indications**, which is the
phenomenon the recent literature on this class is about, so they get their own
group. It is 1.8% of cases, and it is visible.

Distribution, against each molecule's share of all cases: **Semaglutida 34.8% of
dysglycaemia use against 28.4% of all cases**, Tirzepatida 51.3% against 49.6%,
Dulaglutida 8.8% against 15.1%. The off-label glycaemic use leans towards the
weight-channel molecules and away from dulaglutide, though only semaglutide
moves by more than a couple of points — a modest enrichment, not a reversal.

Hypoglycaemia terms (45 cases) are **not** an indication: a GLP-1 is not
prescribed for low blood sugar, so the value is either a glycaemic event in a
diabetic patient or the reporter confusing indication with adverse reaction.
They join `Sin indicación registrada`, which therefore means *no interpretable
indication* rather than strictly *no row* — 45 of its 29,660 cases do have an
`indi` row.

### A second regex ordering defect, after the injection-site one

The rule above uses `DIABET`, not `DIABETES`. An earlier draft used the longer
form and silently lost every term spelled `Diabetic *` — nephropathy, neuropathy,
retinopathy, ketoacidosis, gastroparesis, 50 cases in all — into a bucket that
was not diabetes. Same failure mode as the injection-site rule in §4: a pattern
that looked complete, produced a plausible number, and raised nothing. Both were
found by reproducing a documented figure and failing to match it, which is the
argument for every figure in this file carrying the query that produced it.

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

`indi` carries what the drug was taken for, and it is the cross-dimension axis
the report is built on: **diabetes 76,698** against **weight control 54,858**,
with **dysglycaemia/prediabetes 5,895** as the off-label third — the
Ozempic/Wegovy split. It is imported. `ther` (42.1%) and
`rpsr` (3.2%) are not modelled: neither sustains a dimension.

Two coverage figures, because they answer different questions and an earlier
draft of this file mixed them:

| | Cases | Share |
|---|---|---|
| Any `indi` row at all | 313,029 | **97.2%** — why the table is worth importing |
| An `indi` row at the **principal molecule's** `drug_seq` | 292,329 | 90.8% — what the dimension actually resolves |
| `Product used for unknown indication` at the principal molecule | 149,057 | **46.3%** |
| `Product used for unknown indication` at any `drug_seq` | 165,944 | 51.5% |

**Nearly one case in two does not record why the drug was being taken.** Shown as
its own category and never filtered away — that is itself a measure of
spontaneous-reporting quality, consistent with 69.2% of cases coming from
consumers. (An earlier draft put this at "56%, 180,624 cases", which matches
neither reading.)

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
  - *Still to add, deliberately absent until verified:* EMA marketing
    authorisation dates. No verifiable URL, no row.
- **EMA actions are a second file with a second rule.** Regulatory *actions* by
  the EMA are not approvals and do not have a Drugs@FDA application, so they live
  in `data/external/prac_actions.csv` rather than being forced into the FDA
  file's schema. One rule per agency, and both written down:

  > **EMA** → the **publication date of the EMA communication** that reports the
  > PRAC outcome, with its permanent `ema.europa.eu/en/news/` URL in
  > `source_url`. Each row also records `action_type`
  > (`review_started` / `review_concluded`), because the two dates answer
  > different questions and only the first is a conservative comparator.

  Two rows today, both on semaglutide and NAION: the PRAC **opened** its review
  on **2025-01-17** and **concluded** on **2025-06-06**, recommending that the
  product information add NAION as a *very rare* side effect.

- **The FDA route does not support the NAION claim, and this is recorded so that
  nobody retries it.** Checked directly against openFDA:
  - `drug/label` returns **no mention of NAION, ischaemic optic neuropathy or
    optic neuropathy** in any current US label version for Ozempic, including one
    with `effective_time` in 2026.
  - `drug/drugsfda` does show a near-simultaneous approved **labelling**
    supplement across all three semaglutide products — Ozempic SUPPL-35 and
    SUPPL-37 and Wegovy SUPPL-26 on **2025-10-14**, Rybelsus SUPPL-28 and
    SUPPL-29 on **2025-10-17** — which has the shape of a class-wide safety
    labelling change. **But the endpoint does not say what changed**, and
    attributing those supplements to NAION without a source that states it would
    be exactly the invented-but-plausible date this rule exists to prevent.

  So the comparison the report makes is against the **EMA** action, not a US
  labelling change, and it says so on the page.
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
  - The injection-site rule ran **after** the bleeding rules, so the unanchored
    `(haemorrhage|bleed|ecchymos|haematoma|thrombocytopen)` catch-all claimed
    seven terms first — including `Injection site haemorrhage`, 9,492 rows and
    the 9th most reported clinical term, which sat in *Sistémica y otras*. The
    rule now runs before the bleeding block; its `^` anchor is what makes that
    safe, since it can only match terms that *begin* with a site word. Effect,
    and the gate for it: *Reacción en el punto de inyección* 61,130 → **70,766**
    rows, *Sistémica y otras* 183,068 → **173,432**, every other category
    unchanged, and no term crossing a `grupo` boundary — so 16.1% did not move.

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

  It carries **two levels**, and an earlier draft of this file described them as
  8 categories over 17 — a design that was never materialised. The shipped map
  has:
  - `categoria` — the **14** values above, used on the cross-analysis and detail
    pages and in drillthrough;
  - `grupo` — **3** values (`Reacción clínica`, `Error de uso del producto`,
    `No informativo / desenlace`), which is what the hidden filter and the
    16.1% measures act on.

  14 is already too many for a legend, which is why the executive page ranks
  **preferred terms**, not categories — and why the categorical rule in
  `brand_application.md` puts categories on an axis rather than into colour.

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
- **Selection is by text, and misses misspellings.** A case enters when a GLP-1
  molecule or brand name appears in `prod_ai` or `drugname`. In the one quarter
  still in staging (2026q2), seven cases were left out because the name was
  misspelt with `prod_ai` empty (MONJAURO, MOUNJARNO, MOUNJAURO, MONJURO,
  MOUNJARA, LARAGLUTIDE). The other 21 quarters cannot be measured without
  downloading them again.
- **Deduplication happens after selection.** The latest version of a case is
  chosen among the versions *that matched the GLP-1 pattern*. If a later version
  drops the GLP-1 drug, the earlier one survives as if it were the latest. Five
  such cases are confirmed in 2026q2 (caseid 18265723, 23609981, 24216616,
  25238865, 25853447); again, the other quarters cannot be measured from what is
  stored. This is a real exception to invariant 3 and it is small, not zero.
- **Five bleeding terms are unclassified by a rule that meant to catch them.**
  In `scripts/build_reaction_map.py` the alternatives `melaena`,
  `haematemesis`, `haematochezia`, `epistaxis` and `haematuria` sit inside a
  pattern that also requires "haemorrhage" or "bleed" to follow, so the bare
  terms never match and fall into `Sin clasificar`: 1,487 reaction rows over
  1,477 cases. Simulated on the model's data, classifying them moves coverage
  from 94.0% to 94.2%, the cases with an unclassified term from 40,266 to
  39,201, and one cell of the signal matrix by 0.01 (Exenatida × Tiroidea, 1.54
  to 1.55); 16.1% and the two headline signals do not move. **Not fixed**: the
  map in the repository is byte-for-byte the map the model loaded, and changing
  one without refreshing the other would break that.
- **The thyroid boxed warning is not class-wide, and the source is recorded.**
  openFDA `drug/label`, consulted 2026-12-30
  (`https://api.fda.gov/drug/label.json?search=openfda.brand_name:"<brand>"`):
  the boxed warning *Risk of thyroid C-cell tumors* is on the current US labels
  of liraglutide (Victoza, Saxenda, Xultophy), semaglutide (Ozempic, Wegovy,
  Rybelsus), dulaglutide (Trulicity) and tirzepatide (Mounjaro, Zepbound). It is
  **not** on Byetta (exenatide) or Soliqua (lixisenatide); Bydureon and Adlyxin
  returned no label. So the report says the warning on liraglutide is shared
  with three other molecules — which is why that coincidence supports the
  thyroid signal less than the PRAC review supports the NAION one — and never
  that it is common to the class.
