# DAX measures

All measures live in a dedicated `_Medidas` table, organised into display
folders. The assignment asks for 8 or more, including time intelligence.

## Base (folder: Base)

| Measure | Definition | Note |
|---|---|---|
| `Casos` | `DISTINCTCOUNT(fact_caso[primaryid])` | headline KPI |
| `Reacciones` | `COUNTROWS(fact_reaccion)` | |
| `Casos graves` | `CALCULATE([Casos], fact_caso[es_grave] = TRUE)` | any of DE/LT/HO/DS/CA/RI |
| `% Casos graves` | `DIVIDE([Casos graves], [Casos])` | |
| `Casos mortales` | `CALCULATE([Casos], fact_caso[desenlace_muerte] = TRUE)` | |
| `Reacciones por caso` | `DIVIDE([Reacciones], [Casos])` | |

## Time intelligence (folder: Tiempo)

Requires `dim_calendario` marked as a date table.

| Measure | Definition |
|---|---|
| `Casos YTD` | `TOTALYTD([Casos], dim_calendario[fecha])` |
| `Casos trimestre anterior` | `CALCULATE([Casos], PREVIOUSQUARTER(dim_calendario[fecha]))` |
| `Casos año anterior` | `CALCULATE([Casos], SAMEPERIODLASTYEAR(dim_calendario[fecha]))` |
| `Variación interanual %` | `DIVIDE([Casos] - [Casos año anterior], [Casos año anterior])` |
| `Media móvil 4T` | `AVERAGEX(DATESINPERIOD(dim_calendario[fecha], MAX(dim_calendario[fecha]), -4, QUARTER), [Casos])` |

## Ranking and contribution (folder: Contribución)

| Measure | Definition |
|---|---|
| `Ranking reacción` | `RANKX(ALLSELECTED(dim_reaccion[pt]), [Casos], , DESC)` |
| `% del total` | `DIVIDE([Casos], CALCULATE([Casos], ALLSELECTED(dim_reaccion)))` |

That is 13 measures, 5 of them time intelligence.
