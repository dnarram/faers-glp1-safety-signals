# Data dictionary

Field definitions are transcribed from `ASC_NTS.pdf`, the FDA's own
documentation shipped inside every quarterly extract. Every column lands in
`faers_raw` and `faers_glp1` as `text`; typing happens in Power Query.

## Tables

| Table | Grain | Key |
|---|---|---|
| `demo` | one row per case version | `primaryid` |
| `drug` | one row per drug per case version | `primaryid` + `drug_seq` |
| `reac` | one row per reported reaction | `primaryid` + `pt` |
| `outc` | one row per outcome code | `primaryid` + `outc_cod` |
| `indi` | one row per indication | `primaryid` + `indi_drug_seq` |
| `ther` | one row per therapy interval | `primaryid` + `dsg_drug_seq` |
| `rpsr` | one row per report source | `primaryid` + `rpsr_cod` |
| `deleted_cases` | withdrawn case ids | `caseid` |

## Key fields

| Field | Meaning |
|---|---|
| `primaryid` | Unique report id. **A concatenated key of case id and case version** — this is why deduplication must produce surviving `primaryid`, not `caseid`. |
| `caseid` | Case identifier, stable across versions |
| `caseversion` | Version number; the highest one per `caseid` survives |
| `fda_dt` | Date FDA received the version. **Calendar key** — no nulls |
| `event_dt` | Date of the adverse event. ~59% null; not usable as the calendar key |
| `age` / `age_cod` | Age value and its unit; meaningless apart |
| `sex` | Patient sex (`gndr_cod` in legacy quarters) |
| `prod_ai` | Active ingredient(s); combination products separated by `\` |
| `drugname` | Name as reported; matched alongside `prod_ai` because reporters populate the two inconsistently |
| `role_cod` | Drug role in the event — see `data/external/role_codes.csv` |
| `pt` | Reported reaction, MedDRA preferred term |
| `outc_cod` | Outcome code — see `data/external/outcome_codes.csv` |
| `rept_cod` | Report type. **0% null in all 22 quarters** — PER, EXP, DIR, 30DAY, 5DAY. This is the reporter dimension key |
| `occp_cod` | Reporter occupation (CN, MD, HP, PH, LW). **Degrades badly: 1.5% null in 2025q2, 87% by 2026q2.** Verified as source data, not a load defect. Secondary attribute only; analysis by occupation is valid through 2025q4 |
| `src_quarter` | Added by the loader: which quarterly extract the row came from |

## Code tables

All four are in `data/external/`, transcribed from `ASC_NTS.pdf`:

- `outcome_codes.csv` — DE, LT, HO, DS, CA, RI, OT
- `role_codes.csv` — PS, SS, C, I, DN
- `age_units.csv` — DEC, YR, MON, WK, DY, HR (with conversion factor to years)
- `report_source_codes.csv` — FGN, SDY, LIT, CSM, HP, UF, CR, DT, OTH

### Field coverage, measured over the deduplicated set

| Field | Null | Note |
|---|---|---|
| `fda_dt` | 0% | calendar key |
| `rept_cod` | 0% | reporter dimension key |
| `occr_country` | 3-8% | rising slowly |
| `sex` | ~18% | stable |
| `age` | 30-42% | needs `age_cod` to be meaningful |
| `occp_cod` | 1.5% → 87% | unusable from 2026q1 |

Table coverage by case: `reac`/`drug` 100%, `indi` 97%, `ther` 43.5%,
`outc` 31.7% (serious outcomes only, by design), `rpsr` 3.0%.

`reaction_category_map.csv` is different in kind: it is our own clinical
grouping of preferred terms, **not** a MedDRA hierarchy. See
`transformations.md` §4.
