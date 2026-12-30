#!/usr/bin/env python3
"""Rebuild data/external/reaction_category_map.csv from the observed PTs.

Run from the project root with the FAERS database available:
    python3 scripts/build_reaction_map.py

Two layers, in this order:

1. REVIEWED -- terms carrying a clinical decision, listed explicitly below.
   These are never overwritten by a rule and are marked `revisado` in the
   output, because "a clinician placed this term here" is a different claim
   from "a keyword matched".
2. RULES -- ordered patterns, first match wins. Order is load-bearing; see the
   comments on each block.

The audit that produced the reviewed list is docs/reaction_category_review.md.
"""

from __future__ import annotations

import csv
import os
import pathlib
import re
import subprocess
import sys

# The anti-join is NOT EXISTS, matching sql/06_ids_validos.sql -- the one
# canonical form of the surviving-case set. An earlier version used
# `caseid NOT IN (SELECT caseid FROM deleted_cases)`, which is NULL-unsafe: a
# single NULL caseid on the right makes the whole predicate UNKNOWN and the query
# returns zero rows, with no error. There are no NULLs today (checked), so both
# forms agree at 321,944 -- which is exactly why the trap would have survived
# unnoticed until a future quarter shipped one.
Q = """WITH survivors AS (SELECT DISTINCT ON (caseid) primaryid, caseid FROM faers_glp1.demo
 ORDER BY caseid, nullif(regexp_replace(caseversion,'\\D','','g'),'')::int DESC NULLS LAST),
a AS (SELECT s.primaryid FROM survivors s
      WHERE NOT EXISTS (SELECT 1 FROM faers_glp1.deleted_cases d WHERE d.caseid = s.caseid))
SELECT rc.pt, count(*) FROM faers_glp1.reac rc JOIN a USING (primaryid) GROUP BY 1 ORDER BY 2 DESC"""

# category -> (Spanish label, coarse group, is a GLP-1 signal of interest)
CATEGORIES = {
    "Gastrointestinal": ("Gastrointestinal", "clinica", False),
    "Gastrointestinal motility": ("Motilidad gastrointestinal", "clinica", True),
    "Hepatobiliary and pancreatic": ("Hepatobiliar y pancreática", "clinica", True),
    "Thyroid": ("Tiroidea", "clinica", True),
    "Ophthalmic": ("Oftalmológica", "clinica", True),
    "Neuropsychiatric": ("Neuropsiquiátrica", "clinica", False),
    "Cardiovascular": ("Cardiovascular", "clinica", False),
    "Infections": ("Infecciones", "clinica", False),
    "Metabolic and appetite": ("Metabólica y del apetito", "clinica", False),
    "Systemic and other": ("Sistémica y otras", "clinica", False),
    # A local injection-site reaction is a genuine ADR of the drug, so it
    # groups as clinical -- unlike a dosing error or a device fault.
    "Injection site reaction": ("Reacción en el punto de inyección", "clinica", False),
    "Medication and device error": ("Error de medicación y dispositivo", "producto", False),
    "Lack of efficacy": ("Falta de eficacia", "producto", False),
    "Non-informative": ("No informativo / desenlace", "no_informativo", False),
}
GRUPO_ES = {
    "clinica": "Reacción clínica",
    "producto": "Error de uso del producto",
    "no_informativo": "No informativo / desenlace",
}
GRUPO_EN = {
    "clinica": "Clinical reaction",
    "producto": "Product use error",
    "no_informativo": "Non-informative / outcome",
}

# --- Layer 1: reviewed decisions -------------------------------------------
# Each entry is a clinical judgement recorded during the review of
# docs/reaction_category_review.md, not a keyword match.
REVIEWED: dict[str, str] = {}


def _review(category: str, *terms: str) -> None:
    for t in terms:
        REVIEWED[t] = category


# Infections that predate the category and had been left in Systemic.
_review("Infections", "Nasopharyngitis", "Urinary tract infection")

# The motility category exists to isolate the GLP-1 gastric-emptying mechanism;
# hypomotility is its most literal member and was outside it.
_review("Gastrointestinal motility", "Gastrointestinal hypomotility")

# Flushing and Hot flush are the same vascular event; a benign flush alongside
# myocardial infarction dilutes a category meant to carry serious signal.
_review("Systemic and other", "Flushing", "Hot flush")

# Appetite is centrally regulated, not a gut event -- and for GLP-1 it is the
# intended effect, so counting it as gastrointestinal inflates that category.
_review(
    "Metabolic and appetite",
    "Decreased appetite",
    "Increased appetite",
    "Appetite disorder",
    "Hunger",
    "Food craving",
    "Feeding disorder",
    "Hypophagia",
    "Thirst",
    "Polydipsia",
)

# Eating disorder is psychiatric, not gastrointestinal.
_review("Neuropsychiatric", "Eating disorder", "Vertigo", "Allodynia")

# Obstructive sleep apnoea is a tirzepatide *indication*, not an event of it.
_review("Systemic and other", "Sleep apnoea syndrome")

# Special-situation exposures belong with product handling.
_review(
    "Medication and device error",
    "Maternal exposure during pregnancy",
    "Exposure via skin contact",
    "Product administered at inappropriate site",
    "Product tampering",
)
_review("Systemic and other", "Drug intolerance", "Drug hypersensitivity")

# Hepatic terms were split across Systemic and Gastrointestinal.
_review(
    "Hepatobiliary and pancreatic",
    "Alanine aminotransferase increased",
    "Aspartate aminotransferase increased",
    "Hepatic enzyme increased",
    "Hepatic steatosis",
    "Transaminases increased",
    "Amylase increased",
    "Blood amylase increased",
    "Lipase increased",
    "Blood alkaline phosphatase increased",
    # A cholecystectomy is a marker of biliary disease, not a neutral procedure:
    # a documented exception to the "procedures are systemic" rule.
    "Cholecystectomy",
)

# Outcomes, management decisions and administrative noise. These are not adverse
# events and must not compete with Nausea in a reaction ranking. Death and
# Hospitalisation also arrive through the FAERS outcome field, so counting them
# as reactions double-counts them conceptually.
_review(
    "Non-informative",
    "No adverse event",
    "Unevaluable event",
    "Adverse drug reaction",
    "Ill-defined disorder",
    "Death",
    "Hospitalisation",
    "Surgery",
    "Therapy interrupted",
    "Therapy cessation",
    "Condition aggravated",
    "General physical health deterioration",
    "Disability",
    "Loss of personal independence in daily activities",
    "Disease progression",
    "Treatment noncompliance",
    "Product use issue",
)

# The ten terms that matched no rule.
_review(
    "Systemic and other",
    "Wheezing",
    "Feeling cold",
    "Feeling hot",
    "Road traffic accident",
    "Lymphadenopathy",
    "Fluid retention",
    "Inflammation",
)
_review("Ophthalmic", "Dry eye")
_review("Lack of efficacy", "Drug effect less than expected")
# Hiccups is Respiratory in MedDRA, but in GLP-1 reporting it tracks reflux and
# delayed gastric emptying. Placed in GI deliberately; noted in transformations.
_review("Gastrointestinal", "Hiccups")

# --- Layer 2: ordered rules -------------------------------------------------
RULES: list[tuple[str, str]] = [
    # Outcomes and administrative noise first: "Death" or "Condition aggravated"
    # would otherwise be captured by the broad systemic rule.
    (
        "Non-informative",
        r"^(death|died|sudden death|no adverse|unevaluable|ill-defined|disease progress|therapy (interrupt|cessation|change|non)|treatment (failure|noncompliance)|hospitalis|disabilit|general physical health)",
    ),
    # Local injection-site reactions are genuine ADRs, and are kept apart both
    # from medication errors and from the bleeding rules below. The `^` anchor is
    # what makes it safe to place this first: it can only claim terms that *begin*
    # with a site word, so the anatomical bleeding rules keep everything else.
    # Placed after the bleeding block, it lost seven terms to the unanchored
    # catch-all further down -- including `Injection site haemorrhage` (9,492 rows,
    # the 9th most reported clinical term), which landed in Systemic and other.
    # It must also precede the error rule, which matches "site" as well; the
    # reviewed layer already claims "Product administered at inappropriate site".
    (
        "Injection site reaction",
        r"^(injection|application|infusion|implant|vaccination|instillation) site",
    ),
    # Bleeding is routed by anatomical site BEFORE the cardiovascular rule can
    # claim it: matching "haemorrhage" alone had put vaginal, rectal and
    # cerebral bleeds into Cardiovascular (140 terms, 3,721 rows).
    (
        "Gastrointestinal",
        r"(rectal|gastrointestinal|anal|gastric|oesophageal|duodenal|peptic|haemorrhoid|gingival|melaena|haematemesis|haematochezia).*(haemorrhage|bleed)",
    ),
    (
        "Neuropsychiatric",
        r"(cerebral|intracranial|subarachnoid|subdural|cerebellar|brain).*(haemorrhage|bleed)",
    ),
    ("Ophthalmic", r"(retinal|vitreous|conjunctival|ocular|eye).*(haemorrhage|bleed)"),
    (
        "Systemic and other",
        r"(vaginal|uterine|menstrual|menorrhagia|postmenopausal|intermenstrual|skin|subcutaneous|nasal|epistaxis|urinary|bladder|renal|haematuria|pulmonary|alveolar|wound|post.?procedural).*(haemorrhage|bleed)",
    ),
    (
        "Systemic and other",
        r"^(haemorrhage|bleeding|internal haemorrhage|haematoma|ecchymosis|contusion|bruis|petechia|purpura|thrombocytopenia|blood loss)",
    ),
    ("Systemic and other", r"(haemorrhage|bleed|ecchymos|haematoma|thrombocytopen)"),
    (
        "Lack of efficacy",
        r"(drug ineffective|therapeutic response|therapeutic product effect|product effect|drug effect|efficacy|lack of effect|no therapeutic response)",
    ),
    (
        "Medication and device error",
        r"(device|needle|syringe|^pen |product storage|product communication|product administered|product substitution|product label|product packag|product supply|product prepar|product quality|product complaint|product availability|product tamper|dose administered|dose omission|off label|unapproved|technique|underdose|overdose|misuse|abuse|schedule of product|product dose|expired product|intercepted|medication error|prescrib|dispensing|wrong |incorrect |accidental|counterfeit|compounded|circumstance or information|exposure|adherence|compliance|titration)",
    ),
    # Procedures are not adverse events of the organ operated on. Cholecystectomy
    # is the reviewed exception, above.
    (
        "Systemic and other",
        r"(operation|surgical|procedure|implantation|catheter|transplant|biopsy|endoscop|colonoscop|angioplasty|stent|bypass|resection|amputation)",
    ),
    (
        "Hepatobiliary and pancreatic",
        r"(pancreat|cholelith|cholecyst|biliary|gallbladder|bile duct|lipase|amylase|hepat|liver|jaundice|ascites|cirrhosis|steatosis|transaminase|aminotransferase|bilirubin)",
    ),
    (
        "Gastrointestinal motility",
        r"(gastroparesis|hypomotility|motility|ileus|intestinal obstruct|bowel obstruct|gastric emptying|aspiration|volvulus|obstipation|megacolon|gastric retention|gastric stasis)",
    ),
    ("Thyroid", r"(thyroid|goitre|goiter|calcitonin|c-cell)"),
    (
        "Ophthalmic",
        r"(optic|retino|retinal|macular|vision|visual|blind|ocular|eye |eyelid|conjunctiv|glaucoma|cataract|diplopia|papilloedema|vitreous)",
    ),
    (
        "Metabolic and appetite",
        r"(appetite|hunger|thirst|food craving|feeding disorder|phagia|polydipsia|weight (increase|decrease|loss|gain|fluctuat)|obesity|malnutrit|dehydrat|blood glucose|glycaemi|glycosylated|haemoglobin a1c|hypoglyc|hyperglyc|ketoacidosis|ketosis|acidosis|lipid|cholesterol|triglycerid|electrolyte|sodium|potassium|kalaem|natraem|calcaem|magnesium|uric acid|vitamin|nutrition)",
    ),
    (
        "Neuropsychiatric",
        r"(brain fog|mental|emotion|mania|bipolar|psychosis|delusion|paranoi|obsessive|phobia|withdrawal syndrome|despair|crying|suicid|depress|anxiety|insomnia|panic|psychiat|mood|tremor|headache|dizz|somnolen|migraine|memory|cognit|confus|conscious|seizure|convuls|syncope|paraesthes|allodyn|neuralg|neuropath|gait|dysgeusia|taste|amnesia|hallucin|irritab|agitat|nervous|stress|apath|libido|dementia|encephalo|balance disorder|speech|aphasia|coordination|hypoaesthes|sensory|lethargy|stroke|cerebrovascular|transient ischaemic|restless|parkinson|neurolog|vertigo)",
    ),
    (
        "Cardiovascular",
        r"(cardiac|cardio|heart|palpitat|tachycard|bradycard|arrhythm|fibrillat|blood pressure|hypertens|hypotens|angina|myocard|infarct|thrombo|embol|vascular|vein|venous|arter|circulat|pallor|cyanosis)",
    ),
    (
        "Infections",
        r"(infect|influenza|pneumon|sepsis|septic|abscess|cellulitis|covid|virus|viral|bacter|fungal|candid|herpes|nasopharyng|sinusitis|bronchitis|cystitis|gastroenteritis|pyelonephritis|tonsillitis|otitis|pharyngitis|rhinitis)",
    ),
    (
        "Gastrointestinal",
        r"(gastritis|diverticul|proctitis|steatorrhoea|coeliac|pancolitis|dyschezia|tenesmus|borborygmi|nausea|vomit|diarrh|constipat|abdominal|epigastric|dyspep|eructat|flatulen|gastro|reflux|stomach|bowel|dysphag|colitis|enteritis|hernia|anal |rectal|faec|stool|belching|retching|salivary|dry mouth|oral|tooth|dental|gingiv|tongue|lip |oesophag|hiccup)",
    ),
    (
        "Systemic and other",
        r"(pain|ache|fatigue|asthenia|malaise|rash|pruritus|urticaria|alopecia|arthr|myalg|muscle|musculo|oedema|swelling|pyrexia|fever|chills|renal|kidney|urin|bladder|nephro|anaemia|blood count|platelet|leukocyte|neutrophil|eosinophil|hypersensitiv|allerg|anaphyla|skin|derm|eczema|acne|psoriasis|vitiligo|lichen|rosacea|erythema|hyperhidros|sweat|dyspnoea|cough|respirat|pulmonary|asthma|apnoea|wheez|throat|nasal|rhinorrhoea|dysphonia|bone|fracture|osteo|tendon|joint|back |neck |limb|extremity|cramp|spasm|weakness|menstrua|menopaus|breast|erectile|testicular|ovarian|uterine|pregnan|foetal|lactation|hair|nail |tinnitus|hearing|hypoacus|ear |deaf|fall|injury|accident|contusion|laceration|burn|scar|neoplasm|cancer|carcinoma|tumour|lymphoma|leukaem|melanoma|polyp|cyst|mass|lesion|lymphaden|inflammation|fluid retention|discomfort|feeling|frailty|immobil|sarcopenia|adrenal|pituitary|hormone|abnormal|increased|decreased|elevated|reduced|level|disorder|syndrome|failure|disease)",
    ),
]


def rows_from_db() -> list[tuple[str, int]]:
    # PGDSN, not a hardcoded database name: the project requires every
    # database-touching step to honour it, and a wrong database would silently
    # produce a different -- but perfectly plausible -- map.
    dsn = os.environ.get("PGDSN")
    if not dsn:
        sys.exit("PGDSN is not set; refusing to guess the database")
    # check=True is not optional here. Without it a failed query returns an
    # empty stdout, which parses to zero rows, which rebuilds the map as a
    # header line and only then raises ZeroDivisionError -- after the file has
    # already been destroyed.
    proc = subprocess.run(
        ["psql", dsn, "-tAF\t", "-c", Q],
        capture_output=True,
        text=True,
        check=True,
    )
    return [
        (line.rsplit("\t", 1)[0], int(line.rsplit("\t", 1)[1]))
        for line in proc.stdout.strip().split("\n")
        if line.strip()
    ]


def categorise(pt: str) -> tuple[str | None, str | None]:
    if pt in REVIEWED:
        return REVIEWED[pt], "revisado"
    low = pt.lower()
    for name, rx in RULES:
        if re.search(rx, low):
            return name, "regla"
    return None, None


def main() -> None:
    src = pathlib.Path("data/external/reaction_category_map.csv")
    rows = rows_from_db()
    total = sum(n for _, n in rows)
    # Validate before the destination is opened for writing. The old order
    # truncated a 6,116-term map first and complained afterwards.
    if not rows or total <= 0:
        sys.exit(f"query returned {len(rows)} rows / {total} reaction rows; not writing {src}")
    out: list[dict[str, str]] = []
    cov = 0
    hits: dict[str, int] = {}
    for pt, n in rows:
        cat, origin = categorise(pt)
        if cat is None or origin is None:
            continue
        es, grupo, signal = CATEGORIES[cat]
        out.append(
            {
                "pt": pt,
                "category_en": cat,
                "category_es": es,
                "grupo_en": GRUPO_EN[grupo],
                "grupo_es": GRUPO_ES[grupo],
                "is_signal_of_interest": "TRUE" if signal else "FALSE",
                "asignacion": origin,
            }
        )
        cov += n
        hits[cat] = hits.get(cat, 0) + n
    fields = [
        "pt",
        "category_en",
        "category_es",
        "grupo_en",
        "grupo_es",
        "is_signal_of_interest",
        "asignacion",
    ]
    with src.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in sorted(out, key=lambda x: x["pt"]):
            w.writerow(r)
    print(
        f"  cobertura {100 * cov / total:.1f}%   sin clasificar {100 * (total - cov) / total:.1f}%"
    )
    for k, v in sorted(hits.items(), key=lambda x: -x[1]):
        print(f"    {v:>7,}  {100 * v / total:5.1f}%  {CATEGORIES[k][0]}")
    nr = sum(1 for r in out if r["asignacion"] == "revisado")
    print(f"  {len(out):,} terminos ({nr} revisados, {len(out) - nr} por regla)")


if __name__ == "__main__":
    main()
