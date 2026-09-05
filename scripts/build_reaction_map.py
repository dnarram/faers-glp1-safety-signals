#!/usr/bin/env python3
"""Rebuild data/external/reaction_category_map.csv from the observed PTs.

Run from the project root with the FAERS database available:
    python3 scripts/build_reaction_map.py

Categorisation is deliberately reproducible rather than ad hoc: 94 terms are
hand-assigned and never overwritten, and everything else is matched against the
ordered rules below. Rule order is load-bearing -- bleeding is routed by
anatomical site *before* the cardiovascular rule can claim it, because matching
"haemorrhage" alone had put vaginal, rectal and cerebral bleeds into
Cardiovascular (140 terms, 3,721 rows).

The audit of the 307 terms covering 80% of rows lives in
docs/reaction_category_review.md.

94 terms are hand-assigned and are never overwritten. The rest are assigned by
ordered keyword rules -- first match wins, so order matters.
"""

import csv
import pathlib
import re
import subprocess

Q = """WITH survivors AS (SELECT DISTINCT ON (caseid) primaryid, caseid FROM faers_glp1.demo
 ORDER BY caseid, nullif(regexp_replace(caseversion,'\\D','','g'),'')::int DESC NULLS LAST),
a AS (SELECT s.primaryid FROM survivors s WHERE s.caseid NOT IN (SELECT DISTINCT caseid FROM faers_glp1.deleted_cases))
SELECT rc.pt, count(*) FROM faers_glp1.reac rc JOIN a USING (primaryid) GROUP BY 1 ORDER BY 2 DESC"""

ES = {
    "Gastrointestinal": "Gastrointestinal",
    "Gastrointestinal motility": "Motilidad gastrointestinal",
    "Pancreatobiliary": "Pancreatobiliar",
    "Thyroid": "Tiroidea",
    "Ophthalmic": "Oftalmológica",
    "Neuropsychiatric": "Neuropsiquiátrica",
    "Cardiovascular": "Cardiovascular",
    "Infections": "Infecciones",
    "Systemic and other": "Sistémica y otras",
    "Product use and administration": "Uso y administración del producto",
}
SIGNAL = {"Pancreatobiliary", "Gastrointestinal motility", "Thyroid", "Ophthalmic"}

# Bleeding is routed by SITE before the cardiovascular rule can claim it: a
# keyword match on "haemorrhage" alone put vaginal, rectal and cerebral bleeds
# into Cardiovascular -- 3,721 rows, 12.6% of that category.
RULES = [
    (
        "Gastrointestinal",
        r"(rectal|gastrointestinal|anal|gastric|oesophageal|duodenal|peptic|haemorrhoid|gingival|melaena|haematemesis).*(haemorrhage|bleed)",
    ),
    (
        "Neuropsychiatric",
        r"(cerebral|intracranial|subarachnoid|subdural|cerebellar|brain).*(haemorrhage|bleed)",
    ),
    ("Ophthalmic", r"(retinal|vitreous|conjunctival|ocular|eye).*(haemorrhage|bleed)"),
    (
        "Systemic and other",
        r"(vaginal|uterine|menstrual|menorrhagia|postmenopausal|intermenstrual|skin|subcutaneous|nasal|epistaxis|urinary|bladder|renal|haematuria|pulmonary|alveolar|wound|post.?procedural|injection site).*(haemorrhage|bleed)",
    ),
    (
        "Systemic and other",
        r"^(haemorrhage|bleeding|internal haemorrhage|haematoma|ecchymosis|contusion|bruis|petechia|purpura|thrombocytopenia|anaemia|blood loss)",
    ),
    ("Systemic and other", r"(haemorrhage|bleed|ecchymos|haematoma|thrombocytopen)"),
    # Procedures are not adverse events of the organ they are performed on.
    (
        "Systemic and other",
        r"(operation|surgery|surgical|procedure|implant|catheter|transplant|biopsy|endoscop|colonoscop|angioplasty|stent|bypass|resection|amputation)",
    ),
    (
        "Product use and administration",
        r"(prescribing error|therapeutic product effect|product effect|product complaint|product availability|refusal|omission|adherence|compliance|titration|switch)",
    ),
    (
        "Product use and administration",
        r"(device|needle|syringe|^pen |product use|product storage|product communication|product administered|product substitution|product label|product packag|product supply|dose administered|dose omission|off label|unapproved|technique|underdose|overdose|misuse|abuse|schedule of product|product dose|drug ineffective|therapeutic response|product quality|expired product|product prepar|intercepted|medication error|wrong |incorrect |accidental|^injection site|^application site|^infusion site|prescribed|dispensing|drug intolerance|drug interaction|contraindic|treatment (failure|noncompliance)|self-medication|counterfeit|compounded|circumstance or information)",
    ),
    (
        "Pancreatobiliary",
        r"(pancreat|cholelith|cholecyst|biliary|gallbladder|bile duct|lipase|amylase)",
    ),
    (
        "Gastrointestinal motility",
        r"(gastroparesis|ileus|intestinal obstruct|bowel obstruct|gastric emptying|aspiration|volvulus|impacted|obstipation|megacolon)",
    ),
    ("Thyroid", r"(thyroid|goitre|goiter|calcitonin)"),
    (
        "Ophthalmic",
        r"(optic|retino|retinal|macular|vision|visual|blind|ocular|eye |eyelid|conjunctiv|glaucoma|cataract|diplopia|papilloedema)",
    ),
    (
        "Neuropsychiatric",
        r"(brain fog|mental|emotion|mania|bipolar|psychosis|delusion|paranoi|obsessive|phobia|withdrawal syndrome|feeling of despair|crying)",
    ),
    (
        "Neuropsychiatric",
        r"(suicid|depress|anxiety|insomnia|panic|psychiat|mood|tremor|headache|dizz|somnolen|migraine|memory|cognit|confus|conscious|seizure|convuls|syncope|paraesthes|neuropath|gait|dysgeusia|taste|amnesia|hallucin|irritab|agitat|nervous|stress|apath|libido|sleep|dementia|encephalo|balance disorder|speech|aphasia|coordination|hypoaesthes|sensory|lethargy|stroke|cerebrovascular|transient ischaemic|restless|parkinson|neurolog)",
    ),
    (
        "Cardiovascular",
        r"(cardiac|cardio|heart|palpitat|tachycard|bradycard|arrhythm|fibrillat|blood pressure|hypertens|hypotens|angina|myocard|infarct|thrombo|embol|vascular|vein|venous|arter|circulat|flushing|pallor|cyanosis)",
    ),
    (
        "Infections",
        r"(infect|influenza|pneumon|sepsis|septic|abscess|cellulitis|covid|virus|viral|bacter|fungal|candid|herpes|nasopharyng|sinusitis|bronchitis|cystitis|gastroenteritis|pyelonephritis|tonsillitis|otitis)",
    ),
    (
        "Gastrointestinal",
        r"(gastritis|diverticul|haematochezia|proctitis|steatorrhoea|coeliac|pancolitis|dyschezia|tenesmus|borborygmi|abdominal|epigastric)",
    ),
    (
        "Gastrointestinal",
        r"(nausea|vomit|diarrh|constipat|abdominal|dyspep|eructat|flatulen|gastro|reflux|stomach|bowel|appetite|phagia|dysphag|colitis|enteritis|hernia|anal |rectal|faec|stool|belching|retching|salivary|dry mouth|oral|tooth|dental|gingiv|tongue|lip |oesophag|hepat|liver|jaundice|ascites|food craving|feeding disorder|hunger|thirst|polydipsia|eating)",
    ),
    (
        "Systemic and other",
        r"(acidosis|alkalosis|ketoacidosis|ketosis|psoriasis|vitiligo|lichen|rosacea|pollakiuria|dysuria|nocturia|incontinence|dysphonia|hoarseness|hot flush|discomfort|unevaluable|loss of personal independence|frailty|immobil|sarcopenia|hypercalc|hyponatr|hyperkal|uric acid|gout|thyroiditis|adrenal|pituitary|hormone)",
    ),
    (
        "Systemic and other",
        r"(pain|ache|fatigue|asthenia|malaise|rash|pruritus|urticaria|alopecia|arthr|myalg|muscle|musculo|oedema|swelling|pyrexia|fever|chills|weight|dehydrat|renal|kidney|urin|bladder|nephro|blood glucose|hypoglyc|hyperglyc|glycosylated|diabet|lipid|cholesterol|triglycerid|electrolyte|sodium|potassium|calcium|magnesium|anaemia|blood count|platelet|leukocyte|neutrophil|eosinophil|hypersensitiv|allerg|anaphyla|skin|derm|eczema|acne|erythema|hyperhidros|night sweats|sweating|dyspnoea|cough|respirat|pulmonary|asthma|apnoea|throat|nasal|rhinorrhoea|bone|fracture|osteo|tendon|joint|back |neck |limb|extremity|cramp|spasm|weakness|malnutrit|vitamin|deficiency|menstrua|menopaus|breast|erectile|testicular|ovarian|uterine|pregnan|foetal|lactation|hair|nail |tinnitus|hearing|hypoacus|ear |vertigo|deaf|fall|injury|contusion|laceration|burn|scar|neoplasm|cancer|carcinoma|tumour|lymphoma|leukaem|melanoma|polyp|cyst|mass|lesion|death|died|adverse (drug )?reaction|adverse event|general |condition aggravat|disease progress|no adverse|therapy |hospitalis|abnormal|increased|decreased|elevated|reduced|level|disorder|syndrome|failure|disease)",
    ),
]


def rows_from_db() -> list[tuple[str, int]]:
    out = subprocess.run(
        ["psql", "-d", "faers", "-tAF\t", "-c", Q], capture_output=True, text=True
    ).stdout
    return [
        (line.rsplit("\t", 1)[0], int(line.rsplit("\t", 1)[1]))
        for line in out.strip().split("\n")
        if line.strip()
    ]


def categorise(pt: str, hand: dict[str, dict[str, str]]) -> tuple[str | None, str | None]:
    if pt in hand:
        return hand[pt]["category_en"], "manual"
    low = pt.lower()
    for name, rx in RULES:
        if re.search(rx, low):
            return name, "regla"
    return None, None


if __name__ == "__main__":
    src = pathlib.Path("data/external/reaction_category_map.csv")
    hand = {
        r["pt"]: r
        for r in csv.DictReader(src.open(encoding="utf-8"))
        if r.get("asignacion") == "manual"
    }
    rows = rows_from_db()
    total = sum(n for _, n in rows)
    out: list[dict[str, str]] = []
    cov = 0
    hits: dict[str, int] = {}
    for pt, n in rows:
        cat, origin = categorise(pt, hand)
        if cat is None or origin is None:
            continue
        out.append(
            {
                "pt": pt,
                "category_en": cat,
                "category_es": ES[cat],
                "category_detail_en": hand[pt]["category_detail_en"] if origin == "manual" else cat,
                "category_detail_es": hand[pt]["category_detail_es"]
                if origin == "manual"
                else ES[cat],
                "is_signal_of_interest": hand[pt]["is_signal_of_interest"]
                if origin == "manual"
                else ("TRUE" if cat in SIGNAL else "FALSE"),
                "asignacion": origin,
            }
        )
        cov += n
        hits[cat] = hits.get(cat, 0) + n
    fields = [
        "pt",
        "category_en",
        "category_es",
        "category_detail_en",
        "category_detail_es",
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
        print(f"    {v:>7,}  {100 * v / total:5.1f}%  {ES[k]}")
    nm = sum(1 for r in out if r["asignacion"] == "manual")
    print(f"  {len(out):,} terminos ({nm} manuales, {len(out) - nm} por regla)")
