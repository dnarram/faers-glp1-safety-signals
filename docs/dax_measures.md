# DAX measures

All measures live in a dedicated `_Medidas` table organised into display
folders. Every figure below is the value the measure must return with no filter
applied — they come from SQL against the same data, so a mismatch means the
model is wrong, not the query.

## Two counting rules that govern everything here

**Rows are not cases.** 877,933 reaction rows come from 321,944 cases, a mean of
2.73 reactions each. A "% of reactions" is not a "% of patients affected", and in
pharmacovigilance the second is the one that matters. Every category measure
therefore counts with `DISTINCTCOUNT(fact_reaccion[primaryid])`, never
`COUNTROWS`. The difference is not cosmetic: *Gastrointestinal* is 149,386 rows
but 80,757 cases.

**Filter direction is single, from dimension to fact.** Filtering by a reaction
does not filter `fact_caso`, so a measure defined on `fact_caso` goes
unresponsive when a reaction slicer is active. The fix is per measure, not a
model-wide bidirectional relationship — see *Casos (sensible a reacción)*.

## Calculated columns

**Read from the model**, not from the design. The brief asks for calculated
columns (§3: *"Crea las columnas calculadas que necesites"*), and four exist as
genuine DAX calculated columns:

| Column | Table | Definition | Why a column |
|---|---|---|---|
| `Perfil del caso` | `fact_caso` | `SWITCH` over `RELATEDTABLE(fact_reaccion)`, classifying each case as *Ambos* / *Solo reacción clínica* / *Solo error de producto* / *Solo términos no informativos* | it is the axis of page 2's 100% stacked bar; a measure cannot be an axis |
| `es_categoria_clinica` | `dim_reaccion` | `dim_reaccion[grupo] = "Reacción clínica" && dim_reaccion[categoria] <> "Sin clasificar"` | `ROR relativo` takes its baseline median over it |
| `anio_trimestre` | `dim_calendario` | `FORMAT(dim_calendario[Date], "YYYY") & "Q" & ROUNDUP(MONTH(dim_calendario[Date]) / 3, 0)` | the quarterly axis label |
| `anio_trimestre_orden` | `dim_calendario` | `YEAR(dim_calendario[Date]) * 4 + ROUNDUP(MONTH(dim_calendario[Date]) / 3, 0)` | sorts the above chronologically |

**`es_grave`, `grupo_edad`, `edad_anios`, `pais_codigo`, `ocupacion_codigo` and
`fecha_fda` are Power Query columns, not DAX.** Both kinds are transformation
work, but only the four above are *columnas calculadas* in the sense the brief
means. `es_grave` is not a DAX column, and the age band is
`fact_caso[grupo_edad]`.

### `Perfil del caso` is verified

It reproduces the report's four-way split exactly against the database:
**188,799 / 77,279 / 51,802 / 4,064**, summing to 321,944. The page-2 bar is
therefore already built.

### Why `es_categoria_clinica` excludes `Sin clasificar`

The Power Query merge fills unmatched terms with `grupo = "Reacción clínica"` —
correct for counting cases, wrong for a baseline. Including the residual bucket
moves every molecule's baseline and the published figures with them:

| Molecule | 11 categories | with `Sin clasificar` |
|---|---|---|
| Tirzepatida | **0.46** | 0.44 |
| Dulaglutida | **0.95** | 0.93 |
| Exenatida | **1.00** | 1.12 |
| Liraglutida | **1.80** | 1.97 |
| Semaglutida | **1.99** | 2.02 |

NAION × semaglutide would read **5.75** instead of 5.85. A residual bucket is not
a clinical category.

## Base (folder: 1 Base)

| Measure | Definition | Expected |
|---|---|---|
| `Casos` | `COUNTROWS(fact_caso)` | **321,944** |
| `Casos (por reacción)` | `DISTINCTCOUNT(fact_reaccion[primaryid])` | **321,944** |
| `Reacciones` | `COUNTROWS(fact_reaccion)` | **877,933** |
| `Reacciones por caso` | `DIVIDE([Reacciones], [Casos (por reacción)])` | **2.73** |
| `Casos graves` | `CALCULATE([Casos], fact_caso[es_grave] = TRUE)` | **96,574** |
| `% Casos graves` | `DIVIDE([Casos graves], [Casos])` | **30.0%** |
| `Casos mortales` | `CALCULATE([Casos], fact_caso[DE] = 1)` | **4,159** |
| `% Mortalidad` | `DIVIDE([Casos mortales], [Casos])` | **1.29%** |

`% Casos graves` uses **all cases** as the denominator, not only those present in
`outc`. That is the FAERS-literature convention and it is a declared choice: the
`outc` table has rows only for serious outcomes, so absence means "none
recorded", not "mild". The rate is also driven by **who reports** — consumers
file 69% of cases and record an outcome 22% of the time against a physician's
69% — so any commentary on it must say so.

## Time intelligence (folder: 2 Tiempo)

Requires `dim_calendario` marked as a date table.

| Measure | Definition |
|---|---|
| `Casos YTD` | `TOTALYTD([Casos], dim_calendario[Date])` |
| `Casos año anterior` | `CALCULATE([Casos], SAMEPERIODLASTYEAR(dim_calendario[Date]))` |
| `Variación interanual %` | `DIVIDE([Casos] - [Casos año anterior], [Casos año anterior])` |
| `Casos trimestre anterior` | `CALCULATE([Casos], PREVIOUSQUARTER(dim_calendario[Date]))` |
| `Media móvil 4T` | the four-quarter window `DATESINPERIOD(dim_calendario[Date], MAX(dim_calendario[Date]), -4, QUARTER)`, summed and divided by 4 — **blank unless the window holds four quarters** (see below) |

Cases by year, for checking the calendar is wired correctly: 2021 **23,799** ·
2022 **26,055** · 2023 **40,542** · 2024 **66,382** · 2025 **97,063** ·
2026 **68,103** (half year). `Variación interanual %` for 2025 should read
**+46.2%**.

## The product-use finding (folder: 3 Uso del producto)

The headline number, computed by set arithmetic rather than by iterating 321,944
rows — three `DISTINCTCOUNT`s instead of a row-by-row scan.

| Measure | Definition | Expected |
|---|---|---|
| `Casos con ADR clínica` | `CALCULATE(DISTINCTCOUNT(fact_reaccion[primaryid]), dim_reaccion[grupo] = "Reacción clínica")` | **266,078** |
| `Casos con error de producto` | same, `= "Error de uso del producto"` | **129,081** |
| `Casos solo error de producto` | see below | **51,802** |
| `% solo error de producto` | `DIVIDE([Casos solo error de producto], [Casos])` | **16.1%** |

```
Casos solo error de producto =
VAR ConError  = [Casos con error de producto]
VAR ConClinica = [Casos con ADR clínica]
VAR ConAlguno =
    CALCULATE(
        DISTINCTCOUNT(fact_reaccion[primaryid]),
        dim_reaccion[grupo] IN {"Reacción clínica", "Error de uso del producto"}
    )
VAR Ambos = ConError + ConClinica - ConAlguno
RETURN ConError - Ambos
```

The inclusion–exclusion step is what avoids the row-by-row scan:
129,081 + 266,078 − 317,880 = 77,279 cases with both, and 129,081 − 77,279 =
51,802 with only product-use errors.

## Clinical signals (folder: 4 Señales)

| Measure | Expected | Note |
|---|---|---|
| `Casos con señal de interés` | **38,046** (11.8%) | `dim_reaccion[is_signal_of_interest] = "TRUE"` |
| `Casos MACE` | **4,881** (1.52%) | crosses categories on purpose |
| `Casos suicidalidad` | **1,881** (0.58%) | the class's most scrutinised signal; term list below |
| `Casos motilidad GI` | **8,250** (2.56%) | `CALCULATE(DISTINCTCOUNT(fact_reaccion[primaryid]), dim_reaccion[categoria] = "Motilidad gastrointestinal")` |
| `Casos GI total (incl. motilidad)` | **84,721** (26.3%) | |

`Casos MACE` groups major adverse cardiovascular events across categories, which
the by-organ taxonomy separates by design:

```
Casos MACE =
CALCULATE(
    DISTINCTCOUNT(fact_reaccion[primaryid]),
    fact_reaccion[pt] IN {
        "Myocardial infarction", "Acute myocardial infarction",
        "Cerebrovascular accident", "Ischaemic stroke", "Haemorrhagic stroke",
        "Cerebral infarction", "Transient ischaemic attack",
        "Myocardial ischaemia", "Cardiac failure", "Cardiac failure congestive",
        "Cardiac failure acute", "Pulmonary embolism", "Cardiac arrest",
        "Sudden cardiac death", "Cardiovascular disorder"
    }
)
```

> **Resolved.** At the first model inventory the `.pbix` carried a superseded
> 8-term list that returned 1,803. The saved model (read 2026-12-29) carries the
> 11 terms below and returns **1,881**; `docs/figures.toml` checks that figure
> against the database and names both wrong values.

`Casos suicidalidad` needs its terms written out for the same reason `Casos
MACE` does: it crosses no single category cleanly. It previously carried an
expected value with **no formula attached**, and no query in this repository
reproduced it; that figure is superseded and must not be used. The list below is
the definition, and **1,881** is the only value it returns:

```
Casos suicidalidad =
CALCULATE(
    DISTINCTCOUNT(fact_reaccion[primaryid]),
    fact_reaccion[pt] IN {
        "Suicidal ideation", "Suicide attempt", "Intentional overdose",
        "Completed suicide", "Depression suicidal", "Self-injurious ideation",
        "Intentional self-injury", "Suicidal behaviour", "Suicide threat",
        "Suspected suicide", "Suspected suicide attempt"
    }
)
```

Per-term case counts, so the total can be audited: Suicidal ideation 1,347 ·
Suicide attempt 170 · Intentional overdose 138 · Completed suicide 117 ·
Depression suicidal 114 · Self-injurious ideation 74 · Intentional self-injury
50 · Suicidal behaviour 32 · Suicide threat 6 · Suspected suicide 4 · Suspected
suicide attempt 2. They sum to 2,054 against 1,881 distinct cases, because a
case can carry more than one — which is why the measure is a `DISTINCTCOUNT`
over a term set and not a sum.

**`Casos GI total` cannot be a sum.** Categories are mutually exclusive *per
term* — first matching rule wins — but not *per case*: **4,286 cases carry both**
a gastrointestinal and a motility term. Adding 80,757 + 8,250 double-counts them
and yields 89,007 instead of the true 84,721. The measure must take the union:

```
Casos GI total (incl. motilidad) =
CALCULATE(
    DISTINCTCOUNT(fact_reaccion[primaryid]),
    dim_reaccion[categoria] IN {"Gastrointestinal", "Motilidad gastrointestinal"}
)
```

That exclusivity is the first coherence question a marker asks about the model,
and both readings are available: the strict category and this union.

## Disproportionality (folder: 7 Desproporcionalidad)

Counting cases says what is reported. Disproportionality says what is reported
**more than expected**, which is what makes this a pharmacovigilance report
rather than a descriptive one.

**Intra-class, because that is what the data allows.** `faers_glp1` holds GLP-1
cases only — there is no external comparator, so a classic PRR/ROR against the
whole FAERS database is not computable here. Each molecule is compared against
**the rest of its own class**. That is a published design and it has an
advantage: sharing a therapeutic class partly controls for indication
channelling. It must be labelled as intra-class on every visual.

For molecule M and event E over unique cases: `a` = M with E, `b` = M without E,
`c` = rest of class with E, `d` = rest of class without E.

```dax
ROR intra-clase =
VAR a        = [Casos (por reacción)]
VAR MolTotal = CALCULATE([Casos], ALL(dim_reaccion))
VAR EvtTotal = CALCULATE([Casos (por reacción)], ALL(dim_molecula))
VAR Total    = CALCULATE([Casos], ALL(dim_reaccion), ALL(dim_molecula))
VAR b = MolTotal - a
VAR c = EvtTotal - a
VAR d = Total - MolTotal - c
RETURN DIVIDE(DIVIDE(a, b), DIVIDE(c, d))
```

```dax
ROR IC95 inferior =
VAR a        = [Casos (por reacción)]
VAR MolTotal = CALCULATE([Casos], ALL(dim_reaccion))
VAR EvtTotal = CALCULATE([Casos (por reacción)], ALL(dim_molecula))
VAR Total    = CALCULATE([Casos], ALL(dim_reaccion), ALL(dim_molecula))
VAR b = MolTotal - a
VAR c = EvtTotal - a
VAR d = Total - MolTotal - c
VAR se = SQRT(DIVIDE(1,a) + DIVIDE(1,b) + DIVIDE(1,c) + DIVIDE(1,d))
RETURN IF(a >= 3, [ROR intra-clase] * EXP(-1.96 * se))
```

`ROR IC95 superior` is the same with `+1.96`. `Es señal` returns **text**, not a boolean — `"Sí"` / `"No"`, and `BLANK()`
when the ROR could not be evaluated at all (fewer than three cases). That
distinction matters: a blank means *not evaluable*, and printing `"No"` there
would assert there is no signal where nobody looked. Conditional formatting on
the signals page must therefore be written against text values, not TRUE/FALSE.

Verified against the database, molecule × signal, with the lower bound in
brackets:

| Signal | Cases | Semaglutida | Tirzepatida | Dulaglutida | Liraglutida | Exenatida |
|---|---|---|---|---|---|---|
| NAION | 1,065 | **11.63** [9.94] | 0.16 | 0.12 | 0.53 | — |
| Tiroidea | 2,427 | **1.67** [1.54] | 0.46 | 0.71 | **4.38** [3.90] | **1.54** [1.25] |
| Suicidalidad | 1,881 | **3.00** [2.74] | 0.48 | 0.35 | **2.02** [1.69] | 0.19 |
| Motilidad GI | 8,250 | **2.79** [2.67] | 0.35 | **1.20** [1.13] | **1.13** [1.01] | 0.14 |
| MACE | 4,881 | **1.70** [1.60] | 0.30 | **1.54** [1.44] | **3.47** [3.16] | **1.45** [1.24] |

### The baseline correction — the measure that makes the page honest

Raw intra-class ROR is confounded by each molecule's **case composition**. A
molecule whose cases are dominated by product-use errors and unknown indication
has a diluted clinical fraction, so *every* clinical ROR falls at once; a
molecule with the opposite mix has every clinical ROR rise. Measured as the
median ROR across the 11 clinical categories:

| Molecule | Cases | Baseline | Why |
|---|---|---|---|
| Tirzepatida | 159,560 | **0.46** | diluted — 52.2% of its cases record no indication |
| Dulaglutida | 48,551 | 0.95 | neutral |
| Exenatida | 8,069 | 1.00 | neutral |
| Liraglutida | 11,759 | 1.80 | clinically enriched |
| Semaglutida | 91,504 | **1.99** | clinically enriched — why it "signalled" in everything |

```dax
ROR relativo =
VAR Categorias =
    CALCULATETABLE(
        VALUES(dim_reaccion[categoria]),
        REMOVEFILTERS(dim_reaccion),
        dim_reaccion[es_categoria_clinica] = TRUE()
    )
VAR LineaBase =
    MEDIANX(
        Categorias,
        VAR cat = dim_reaccion[categoria]
        RETURN
            CALCULATE(
                [ROR intra-clase],
                REMOVEFILTERS(dim_reaccion),
                dim_reaccion[categoria] = cat
            )
    )
RETURN DIVIDE([ROR intra-clase], LineaBase)
```

**Two things in that measure are load-bearing, and an earlier draft got both
wrong.**

`REMOVEFILTERS(dim_reaccion)` clears the **whole** dimension, not one column. The
first version used `ALL(dim_reaccion[categoria])`, which removes the filter on
that column only — so a visual filtering by preferred term keeps that filter, the
median is computed inside the term itself, and the measure returns **1.00**
everywhere. It fails by looking plausible, not by erroring.

The baseline runs over the **11 classified clinical categories, excluding
`Sin clasificar`**. That exclusion has to live in the column definition, because
the Power Query merge fills unmatched terms with `grupo = "Reacción clínica"` —
correct for counting cases, wrong for the baseline. Including the residual bucket
moves every molecule's baseline and the published figures with them:

| Molecule | 11 categories | with `Sin clasificar` |
|---|---|---|
| Tirzepatida | **0.46** | 0.44 |
| Dulaglutida | **0.95** | 0.93 |
| Exenatida | **1.00** | 1.12 |
| Liraglutida | **1.80** | 1.97 |
| Semaglutida | **1.99** | 2.02 |

NAION × semaglutide would read **5.75** instead of 5.85, and thyroid ×
liraglutide **2.22** instead of 2.43. A residual bucket is not a clinical
category, and the column says so:

```dax
es_categoria_clinica =
dim_reaccion[grupo] = "Reacción clínica"
    && dim_reaccion[categoria] <> "Sin clasificar"
```

**A baseline other than 1 is composition, not safety.** Dividing by it is one
line and it changes the conclusion:

| Signal × molecule | Raw ROR | Relative | Verdict |
|---|---|---|---|
| NAION × Semaglutida | 11.63 | **5.85×** | stands out |
| Tiroidea × Liraglutida | 4.38 | **2.43×** | stands out |
| MACE × Liraglutida | 3.47 | 1.92× | at baseline |
| Suicidalidad × Semaglutida | 3.00 | 1.51× | at baseline |
| Motilidad GI × Semaglutida | 2.79 | 1.40× | at baseline |
| Tiroidea × Semaglutida | 1.67 | 0.84× | **below** its own baseline |

Uncorrected, semaglutide signals in all five and tirzepatide in none — and
neither is true. Corrected, **two survive**. Two sharp signals are worth more
than five correlated ones: a report presenting five mutually correlated findings
is presenting an artefact.

**The closing argument.** The two survivors are exactly the two with documented
regulatory action — the NAION labelling review and liraglutide's thyroid C-cell
warning. **Neither fact enters the calculation**; no variable in the model knows
which drugs have had label changes. The method recovering them unaided, from
877,933 rows of free text, is external validation.

### Prospective detection — the cumulative measure

The report does not just find the signal; it shows **when the signal became
findable**. The same ROR, accumulated quarter by quarter:

```dax
ROR IC95 inferior acumulado =
CALCULATE(
    [ROR IC95 inferior],
    FILTER(ALL(dim_calendario), dim_calendario[Date] <= MAX(dim_calendario[Date]))
)
```

NAION × semaglutide, measured over the cumulative window:

| Quarter | Cumulative cases | ROR | IC95 lower | |
|---|---|---|---|---|
| 2022Q3 | 3 | 4.24 | 0.71 | below threshold |
| 2023Q1 | 4 | 5.63 | 1.03 | crosses at a ≥ 3 |
| **2023Q3** | **5** | **6.87** | **1.33** | **crosses at a ≥ 5 — the quoted figure** |
| 2024Q1 | 8 | 11.68 | 2.48 | |
| 2024Q2 | 11 | 11.02 | 3.08 | crosses at a ≥ 10 |
| 2024Q3 | 45 | 20.49 | 8.74 | crosses at a ≥ 20 |
| 2025Q1 | 146 | 17.53 | 11.38 | volume takes off |
| 2026Q2 | 874 | 11.63 | 9.94 | final |

### The threshold is a sensitivity analysis, not a choice to defend

A crossing at **a = 4** is statistically fragile, and it is the first question a
marker asks. The answer is not a better single number — it is the whole curve:

| Minimum cases | Crossing | a | ROR | IC95 lower | Quarters before the PRAC opened its review |
|---|---|---|---|---|---|
| a ≥ 3 (the standard screening criterion) | 2023Q1 | 4 | 5.63 | 1.03 | **8** |
| **a ≥ 5** | **2023Q3** | **5** | **6.87** | **1.33** | **6** |
| a ≥ 10 | 2024Q2 | 11 | 11.02 | 3.08 | **3** |
| a ≥ 20 | 2024Q3 | 45 | 20.49 | 8.74 | **2** |

**At no threshold does the method arrive late.** The lead shrinks from eight
quarters to two, but it never disappears — and that is a stronger result than any
one of the four numbers, because it cannot be attacked by questioning the
threshold. The answer to "why that threshold?" is the table.

**The report quotes a ≥ 5: six quarters.** a = 4 does not survive scrutiny, and
a ≥ 10 throws away real lead time. Six quarters is eighteen months, and it rests
on a lower bound of **1.33**, not 1.03.

### What it is compared against, and what it is not

The comparator is the **EMA**, from `data/external/prac_actions.csv`: the PRAC
**opened** its review of semaglutide and NAION on **2025-01-17** (2025Q1) and
**concluded** on **2025-06-06** (2025Q2), recommending NAION be added to the
product information as a *very rare* side effect. The opening date is the
conservative comparator and the one the report uses.

**Two limits, stated with the finding.**

1. This is a **reconstruction**, not a prospective run: it slices the final
   deduplicated set by `fda_dt`. A real prospective screening would have used the
   data as it stood each quarter, with different case versions. It approximates
   what screening would have seen; it does not reproduce it.
2. The claim is **"before the EMA opened its review"**, never "before the US
   label changed". openFDA's `drug/label` shows no NAION text in any current US
   label version, and the October-2025 labelling supplements are not attributable
   without a source saying what they contained — see `transformations.md` §4.

**Three readings the report must forbid.** A ROR is a reporting ratio, not a
risk: FAERS has no exposure denominator. A ROR below 1 is **not protective** — it
means the signal weighs less in that molecule than in the rest of the class. And
a signal is a hypothesis requiring investigation, never a causal conclusion.

**Tirzepatide is below 1 in all five, and that is composition, not safety.**
52.2% of its cases record no indication and a high share are product-use errors,
so its clinical-reaction fraction is diluted and every clinical ROR falls at
once. A low ROR across five independent signals simultaneously is the signature
of a composition bias. That note belongs on the page, not in a footnote.

## Contribution and ranking (folder: 5 Contribución)

| Measure | Definition |
|---|---|
| `Ranking categoría` | `RANKX(ALLSELECTED(dim_reaccion[categoria]), [Casos (por reacción)], , DESC)` |
| `% del total` | `DIVIDE([Casos (por reacción)], CALCULATE([Casos (por reacción)], ALLSELECTED(dim_reaccion)))` |

## Filter direction (folder: 6 Técnicas)

```
Casos (sensible a reacción) =
CALCULATE(
    COUNTROWS(fact_caso),
    CROSSFILTER(fact_caso[primaryid], fact_reaccion[primaryid], BOTH)
)
```

Relationships stay single-direction by default; this measure opens the path only
where it is needed, which is the behaviour the enunciado asks to review. Without
it, a KPI card built on `fact_caso` ignores a reaction-category slicer entirely —
and, importantly, shows no error while doing it.

## Measures added for the report layer

Fifteen measures were added while the pages were built (2026-12-28 and -29),
because the page layer needed things only a measure can supply without touching
the columns: a signal as a matrix column, a marker on a categorical axis, a
percentage of a visible total. **Adding only measures was deliberate**:
a new calculated column or table would have forced a refresh of the whole Power
Query chain, and a measure changes nothing that is stored.

| Measure | Folder | Definition | Used by |
|---|---|---|---|
| `% con señal de interés` | 4 Señales | `DIVIDE([Casos con señal de interés], [Casos])` | page 1, KPI 5 — **11.8%** |
| `% de casos` | 5 Contribución | `DIVIDE([Casos], CALCULATE([Casos], ALLSELECTED()))` | page 2, the case-profile and indication bars |
| `% de fila (indicación)` | 5 Contribución | `DIVIDE([Casos], CALCULATE([Casos], REMOVEFILTERS(dim_indicacion)))` | page 4, the colour of the molecule × indication matrix |
| `Línea base de molécula` | 7 Desproporcionalidad | the `MEDIANX` inside `ROR relativo`, exposed on its own | page 3, matrix column *Línea base* |
| `ROR relativo · NAION` | 7 Desproporcionalidad | `CALCULATE([ROR relativo], REMOVEFILTERS(dim_reaccion), dim_reaccion[pt] IN { 3 terms })` | page 3, matrix |
| `ROR relativo · Tiroidea` | 7 Desproporcionalidad | `CALCULATE([ROR relativo], REMOVEFILTERS(dim_reaccion), dim_reaccion[categoria] = "Tiroidea")` | page 3, matrix |
| `ROR relativo · MACE` | 7 Desproporcionalidad | `CALCULATE([ROR relativo], REMOVEFILTERS(dim_reaccion), dim_reaccion[pt] IN { 15 terms })` | page 3, matrix |
| `ROR relativo · Suicidalidad` | 7 Desproporcionalidad | `CALCULATE([ROR relativo], REMOVEFILTERS(dim_reaccion), dim_reaccion[pt] IN { 11 terms })` | page 3, matrix |
| `ROR relativo · Motilidad GI` | 7 Desproporcionalidad | `CALCULATE([ROR relativo], REMOVEFILTERS(dim_reaccion), dim_reaccion[categoria] = "Motilidad gastrointestinal")` | page 3, matrix |
| `Umbral de cribado` | 7 Desproporcionalidad | `1` | page 3, the dashed reference series of the detection curve |
| `Cruce del umbral (a ≥ 5)` | 7 Desproporcionalidad | `[ROR IC95 inferior acumulado]` only in the quarter `dim_sensibilidad` marks as quoted, blank elsewhere | page 3, the diamond on the curve — **1.33** at 2023Q3 |
| `Apertura de la revisión del PRAC` | 7 Desproporcionalidad | the same, only in the quarter holding `dim_accion_prac`'s `review_started` date | page 3, the square on the curve — 2025Q1 |
| `IC95 inferior en el cruce` | 7 Desproporcionalidad | `MAX(dim_sensibilidad[ic95_inferior])` | page 3, sensitivity table (the column itself is formatted as an integer) |
| `Hito FDA · aprobación` | 2 Tiempo | `[Casos]` only in quarters holding an in-window original approval of `dim_hito_regulatorio` | page 4, diamonds on the quarterly series |
| `Hito FDA · nueva indicación` | 2 Tiempo | the same for supplements (`application_number` contains `SUPPL`) | page 4, the square on the quarterly series |

The term lists inside the three list-based signal measures are the lists of
`Casos MACE`, `Casos suicidalidad` and the NAION definition above.

**The marker measures are how a categorical axis gets an annotation.** Power BI
cannot pin a label on a categorical axis. A measure that is blank everywhere but
in one quarter draws exactly one point of a line series, and that point moves
with the data instead of being a shape placed by hand.

### A filter on the reaction group reaches the signal measures

As first written, the five `ROR relativo · …` measures added a filter on
`dim_reaccion[pt]` or `[categoria]` and did **not** clear the rest of
`dim_reaccion`. A filter on `dim_reaccion[grupo]` coming from the page therefore
intersected with the term list. *Intentional overdose* is one of the 11 suicidality terms and is classed as
a product-use error, so a page filter `grupo = "Reacción clínica"` silently
turned the signal into a 10-term one:

| | Cases | Tirzepatida | Semaglutida | Dulaglutida | Liraglutida | Exenatida |
|---|---|---|---|---|---|---|
| with the page filter (wrong) | 1,814 | 1.08 | 1.52 | 0.36 | 1.05 | 0.19 |
| **as defined** | **1,881** | **1.05** | **1.51** | **0.37** | **1.12** | **0.19** |

No other signal moved: every NAION and MACE term is clinical, and the other two
are whole clinical categories. It was found by reconciling the exported PDF
against the model's own data, not by looking at the page — the values were
plausible. **Both ends are now closed.** The page filter was removed (see
`report_pages.md`), and the measures were rewritten with
`REMOVEFILTERS(dim_reaccion)` so that each one fixes its own set of reactions
whatever else is filtering the dimension. The second fix moves no number on any
page as built — its gate is that the matrix is unchanged — but it removes the
way the first defect happened.

### `Media móvil 4T` divided by four whatever the window held

Until 2026-12-30 the measure summed the last four quarters and
divided by 4 unconditionally. At the start of the window there are not four
quarters to sum, so the first three points were understated — 2021Q1 read
**1,581** against 6,323 actual cases, 2021Q2 2,941, 2021Q3 4,630 — and the dashed
line on page 4 appeared to climb out of nothing. It now returns blank until the
window holds four quarters; the first value is 2021Q4, **5,950**.

### Measures the pages do not use

Nine measures exist in the model and feed no visual: `Reacciones por caso`,
`Casos motilidad GI`, `Casos GI total (incl. motilidad)`, `Casos MACE`,
`Casos suicidalidad`, `Ranking categoría`, `% del total`, `ROR IC95 superior`
and `Es señal`. They are documented above because they define figures the text
quotes, but nobody should look for them on a page.

### Format strings

Every count measure is `#,0`; shares are `0.0\ %` (two decimals for
`% Mortalidad`, none for `% de fila (indicación)`); the signal measures are
`0.00\×`. At the first inventory most counts were `0`, which printed
`87572` on a card.

**47 measures**: 8 base, 7 time (5 of them time intelligence), 4 product use,
6 signals, 4 contribution, 1 technical and 17 disproportionality — the brief asks
for 8 or more, including at least one using the calendar table.
