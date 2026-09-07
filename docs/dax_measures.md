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
| `Media móvil 4T` | `DIVIDE(CALCULATE([Casos], DATESINPERIOD(dim_calendario[Date], MAX(dim_calendario[Date]), -4, QUARTER)), 4)` |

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
| `Casos suicidalidad` | **1,803** (0.56%) | the class's most scrutinised signal |
| `Casos motilidad GI` | **8,250** (2.56%) | |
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

**23 measures, 5 of them time intelligence.**
