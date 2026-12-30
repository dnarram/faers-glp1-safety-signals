# Data dictionary

Field definitions are transcribed from `ASC_NTS.pdf`, the FDA's own
documentation shipped inside every quarterly extract. Every column lands in
`faers_raw` and `faers_glp1` as `text`; typing happens in Power Query.

## Tables

| Table | Grain | Identifying columns |
|---|---|---|
| `demo` | one row per case version | `primaryid` |
| `drug` | one row per drug per case version | `primaryid` + `drug_seq` |
| `reac` | one row per reported reaction | `primaryid` + `pt` |
| `outc` | one row per outcome code | `primaryid` + `outc_cod` |
| `indi` | one row per indication | `primaryid` + `indi_drug_seq` |
| `ther` | one row per therapy interval | `primaryid` + `dsg_drug_seq` |
| `rpsr` | one row per report source | `primaryid` + `rpsr_cod` |
| `deleted_cases` | withdrawn case ids | `caseid` |

**None of these is a unique key in the loaded data**, and nothing may be built
on the assumption that it is. `drug` has 16,856 (`primaryid`, `drug_seq`)
groups with more than one row — the FDA publishes multi-row regimens — and
`reac`, `indi` and `ther` repeat too. `demo` repeats four `primaryid`, which
the FDA republished unchanged in consecutive quarters.

## Key fields

| Field | Meaning |
|---|---|
| `primaryid` | Unique report id. **A concatenated key of case id and case version** — this is why deduplication must produce surviving `primaryid`, not `caseid`. |
| `caseid` | Case identifier, stable across versions |
| `caseversion` | Version number; the highest one per `caseid` survives |
| `fda_dt` | Date FDA received the version. **Calendar key** — no nulls |
| `event_dt` | Date of the adverse event. 57.5% null; not usable as the calendar key |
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
- `report_source_codes.csv` — FGN, SDY, LIT, CSM, HP, UF, CR, DT, OTH. Kept
  for reference; the model does not read it, because `rpsr` is not imported.

### Field coverage, over the 321,944 analysable cases

| Field | Null, whole window | Range across the 22 quarters | Note |
|---|---|---|---|
| `fda_dt` | 0% | 0% | calendar key |
| `rept_cod` | 0% | 0% | reporter dimension key |
| `occr_country` | 5.9% | 0 – 12.4% | |
| `sex` | 15.0% | 7.0 – 23.3% | |
| `age` | 38.9% | 25.6 – 56.8% | needs `age_cod` to be meaningful |
| `occp_cod` | 14.3% | 1.5% → 87% | unusable from 2026q1 |

Table coverage by case, same population: `reac`/`drug` 100%, `indi` 97.2%,
`ther` 42.1%, `outc` 30.0% (serious outcomes only, by design), `rpsr` 3.2%.

`reaction_category_map.csv` is different in kind: it is our own clinical
grouping of preferred terms, **not** a MedDRA hierarchy. See
`transformations.md` §4.
