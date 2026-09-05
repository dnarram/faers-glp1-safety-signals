# Revisión de la categorización de reacciones

Los **307 términos** de esta lista acumulan el **80 % de las 877,933 filas**
de reacción. Si estos están bien, el error residual en los ~5.800 términos de la
cola no mueve ningún gráfico.

**Cómo usar este fichero.** Léelo de arriba abajo y marca lo que no te convenza.
La columna *origen* dice si la asignación es manual o de una regla de palabras
clave. Las de regla llevan ⚠️ y son 214 de los 307: son las que hay
que mirar con lupa. Devuélveme los cambios como «término → categoría».

## Contexto para decidir

- **Cardiovascular** e **Infecciones** se crearon íntegramente por regla, sin base
  manual previa. Son las más expuestas.
- **Defecto ya corregido:** la regla cardiovascular capturaba cualquier término con
  *haemorrhage* y arrastraba hemorragia vaginal, rectal, gastrointestinal y
  cerebral — 3.721 filas, el 12,6 % de la categoría. Ahora el sangrado se enruta
  **por localización**: rectal y digestiva a Gastrointestinal, cerebral a
  Neuropsiquiátrica, retiniana a Oftalmológica, el resto a Sistémica.
- **Los procedimientos** (*Cardiac operation*, *Endoscopy*) van a «Sistémica y
  otras»: una operación no es un acontecimiento adverso del órgano en que se
  practica.
- **Thrombocytopenia**, **Peripheral swelling**, **Oedema peripheral** y
  **Pallor** se sacaron de Cardiovascular por el mismo motivo.

## Caso límite que decides tú

**Hemorragia gastrointestinal** (224 filas) está ahora en «Gastrointestinal». En
el contexto GLP-1 podría defenderse en «Motilidad gastrointestinal», o como
categoría propia junto al resto de sangrados. No hay respuesta correcta, hay
respuesta razonada — y la que elijas va a `transformations.md`, porque es
justo el tipo de cosa que se pregunta en una defensa.

---

## Uso y administración del producto

*65 términos · 230,292 filas · 43 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 35,679 | Incorrect dose administered | manual |
| 22,495 | Injection site pain | manual |
| 19,353 | Off label use | manual |
| 12,785 | Drug ineffective | manual |
| 12,576 | Extra dose administered | manual |
| 9,548 | Product dose omission issue | manual |
| 9,492 | Injection site haemorrhage | manual |
| 7,631 | Inappropriate schedule of product administration | manual |
| 6,605 | Injection site erythema | manual |
| 5,987 | Accidental underdose | manual |
| 5,552 | Wrong technique in product usage process | manual |
| 5,532 | Injection site bruising | manual |
| 4,375 | Product use in unapproved indication | manual |
| 3,933 | Injection site pruritus | manual |
| 3,880 | Device leakage | manual |
| 3,584 | Injection site mass | manual |
| 2,996 | Accidental overdose | manual |
| 2,760 | Device malfunction | regla ⚠️ |
| 2,710 | Incorrect dose administered by device | regla ⚠️ |
| 2,579 | Injection site reaction | manual |
| 2,564 | Injection site swelling | manual |
| 2,405 | Condition aggravated | manual |
| 2,280 | Product storage error | regla ⚠️ |
| 2,244 | Product use issue | regla ⚠️ |
| 2,241 | Therapeutic response changed | manual |
| 2,114 | Wrong technique in device usage process | regla ⚠️ |
| 2,086 | Injection site rash | manual |
| 1,862 | Injury associated with device | regla ⚠️ |
| 1,848 | Injection site injury | regla ⚠️ |
| 1,730 | Drug interaction | regla ⚠️ |
| 1,624 | Injection site urticaria | regla ⚠️ |
| 1,619 | Product administered at inappropriate site | regla ⚠️ |
| 1,594 | Device delivery system issue | regla ⚠️ |
| 1,436 | Drug dose omission by device | regla ⚠️ |
| 1,433 | Overdose | regla ⚠️ |
| 1,334 | Drug intolerance | regla ⚠️ |
| 1,256 | Device issue | regla ⚠️ |
| 1,198 | Needle issue | regla ⚠️ |
| 1,116 | Product communication issue | regla ⚠️ |
| 1,049 | Product dispensing error | regla ⚠️ |
| 1,017 | Accidental exposure to product | regla ⚠️ |
| 993 | Intentional product misuse | regla ⚠️ |
| 972 | Underdose | regla ⚠️ |
| 958 | Device use issue | regla ⚠️ |
| 750 | Injection site discharge | regla ⚠️ |
| 730 | Injection site discomfort | regla ⚠️ |
| 667 | Injection site irritation | regla ⚠️ |
| 660 | Injection site extravasation | regla ⚠️ |
| 621 | Intentional product use issue | regla ⚠️ |
| 614 | Injection site hypersensitivity | regla ⚠️ |
| 607 | Device difficult to use | regla ⚠️ |
| 588 | Intercepted product dispensing error | regla ⚠️ |
| 564 | Intercepted product selection error | regla ⚠️ |
| 545 | Product prescribing error | regla ⚠️ |
| 540 | Injection site vesicles | regla ⚠️ |
| 518 | Therapeutic product effect incomplete | regla ⚠️ |
| 464 | Intentional dose omission | regla ⚠️ |
| 462 | Device defective | regla ⚠️ |
| 448 | Product label confusion | regla ⚠️ |
| 439 | Injection site warmth | regla ⚠️ |
| 434 | Product quality issue | regla ⚠️ |
| 409 | Product dose omission in error | regla ⚠️ |
| 409 | Therapeutic product effect decreased | regla ⚠️ |
| 402 | Injection site discolouration | regla ⚠️ |
| 396 | Incorrect route of product administration | regla ⚠️ |

## Sistémica y otras

*115 términos · 202,619 filas · 88 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 12,527 | Blood glucose increased | manual |
| 11,074 | Fatigue | manual |
| 10,190 | Decreased appetite | manual |
| 9,444 | Weight decreased | manual |
| 8,582 | Weight increased | manual |
| 6,773 | Illness | manual |
| 5,321 | Malaise | manual |
| 5,097 | Asthenia | manual |
| 5,082 | Pain | manual |
| 4,978 | Dehydration | manual |
| 4,104 | Glycosylated haemoglobin increased | manual |
| 4,014 | Alopecia | manual |
| 3,796 | Dyspnoea | manual |
| 3,742 | Feeling abnormal | manual |
| 3,654 | Blood glucose decreased | manual |
| 3,597 | Arthralgia | manual |
| 3,510 | Hunger | manual |
| 3,432 | Pruritus | manual |
| 3,333 | Rash | manual |
| 3,176 | Fall | manual |
| 2,610 | Back pain | manual |
| 2,564 | Pain in extremity | regla ⚠️ |
| 2,561 | Cough | manual |
| 2,251 | Acute kidney injury | manual |
| 2,169 | Nasopharyngitis | manual |
| 2,115 | Muscle spasms | regla ⚠️ |
| 1,977 | Urinary tract infection | manual |
| 1,873 | Hypersensitivity | manual |
| 1,866 | Hypoglycaemia | manual |
| 1,805 | Weight loss poor | regla ⚠️ |
| 1,735 | Death | regla ⚠️ |
| 1,733 | Myalgia | regla ⚠️ |
| 1,632 | Urticaria | regla ⚠️ |
| 1,593 | Pyrexia | regla ⚠️ |
| 1,556 | Chest pain | regla ⚠️ |
| 1,467 | Peripheral swelling | regla ⚠️ |
| 1,430 | Blood glucose abnormal | regla ⚠️ |
| 1,398 | Drug hypersensitivity | regla ⚠️ |
| 1,389 | Hyperhidrosis | regla ⚠️ |
| 1,272 | Maternal exposure during pregnancy | regla ⚠️ |
| 1,230 | Chills | regla ⚠️ |
| 1,165 | Hypoacusis | regla ⚠️ |
| 1,115 | Asthma | regla ⚠️ |
| 1,090 | Adverse drug reaction | regla ⚠️ |
| 1,085 | Diabetes mellitus inadequate control | regla ⚠️ |
| 968 | Oropharyngeal pain | regla ⚠️ |
| 962 | No adverse event | regla ⚠️ |
| 961 | Renal failure | regla ⚠️ |
| 956 | Nephrolithiasis | regla ⚠️ |
| 945 | Muscular weakness | regla ⚠️ |
| 942 | Contusion | regla ⚠️ |
| 938 | Diabetic ketoacidosis | regla ⚠️ |
| 938 | Hospitalisation | regla ⚠️ |
| 903 | Erythema | regla ⚠️ |
| 898 | Diabetes mellitus | regla ⚠️ |
| 890 | Surgery | regla ⚠️ |
| 819 | Arthritis | regla ⚠️ |
| 817 | Renal impairment | regla ⚠️ |
| 810 | Lactic acidosis | regla ⚠️ |
| 803 | Discomfort | regla ⚠️ |
| 803 | Chest discomfort | regla ⚠️ |
| 796 | Vertigo | regla ⚠️ |
| 792 | Swelling | regla ⚠️ |
| 781 | Chronic kidney disease | regla ⚠️ |
| 766 | Neck pain | regla ⚠️ |
| 750 | Hot flush | regla ⚠️ |
| 719 | Burning sensation | regla ⚠️ |
| 710 | Pollakiuria | regla ⚠️ |
| 707 | Mobility decreased | regla ⚠️ |
| 706 | Dysphonia | regla ⚠️ |
| 691 | Blood glucose fluctuation | regla ⚠️ |
| 682 | Dry skin | regla ⚠️ |
| 680 | Unevaluable event | regla ⚠️ |
| 671 | Renal disorder | regla ⚠️ |
| 662 | Loss of personal independence in daily activities | regla ⚠️ |
| 642 | Rhinorrhoea | regla ⚠️ |
| 620 | Psoriasis | regla ⚠️ |
| 615 | Therapy interrupted | regla ⚠️ |
| 599 | Nasal congestion | regla ⚠️ |
| 598 | Rash pruritic | regla ⚠️ |
| 591 | Hyperglycaemia | regla ⚠️ |
| 580 | Neoplasm malignant | regla ⚠️ |
| 578 | Anaemia | regla ⚠️ |
| 576 | Anaphylactic reaction | regla ⚠️ |
| 572 | Sensitive skin | regla ⚠️ |
| 570 | Muscle atrophy | regla ⚠️ |
| 555 | Joint swelling | regla ⚠️ |
| 535 | Euglycaemic diabetic ketoacidosis | regla ⚠️ |
| 531 | Musculoskeletal stiffness | regla ⚠️ |
| 515 | Productive cough | regla ⚠️ |
| 505 | Blood creatinine increased | regla ⚠️ |
| 504 | Blood cholesterol increased | regla ⚠️ |
| 500 | Throat irritation | regla ⚠️ |
| 500 | General physical health deterioration | regla ⚠️ |
| 493 | Rheumatoid arthritis | regla ⚠️ |
| 492 | Alanine aminotransferase increased | regla ⚠️ |
| 491 | Haemorrhage | regla ⚠️ |
| 466 | Breast cancer | regla ⚠️ |
| 466 | Swelling face | regla ⚠️ |
| 464 | Malnutrition | regla ⚠️ |
| 464 | Skin exfoliation | regla ⚠️ |
| 460 | Therapy cessation | regla ⚠️ |
| 455 | Pain of skin | regla ⚠️ |
| 455 | Oedema peripheral | regla ⚠️ |
| 451 | Weight fluctuation | regla ⚠️ |
| 449 | Blood potassium decreased | regla ⚠️ |
| 443 | Ill-defined disorder | regla ⚠️ |
| 442 | Skin burning sensation | regla ⚠️ |
| 441 | Limb injury | regla ⚠️ |
| 425 | Metabolic acidosis | regla ⚠️ |
| 408 | Vaginal haemorrhage | regla ⚠️ |
| 404 | Oxygen saturation decreased | regla ⚠️ |
| 398 | Arthropathy | regla ⚠️ |
| 398 | Tinnitus | regla ⚠️ |
| 395 | Exposure via skin contact | regla ⚠️ |

## Gastrointestinal

*33 términos · 150,088 filas · 20 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 35,306 | Nausea | manual |
| 20,678 | Diarrhoea | manual |
| 19,886 | Vomiting | manual |
| 13,171 | Constipation | manual |
| 8,473 | Abdominal pain upper | manual |
| 6,114 | Abdominal pain | manual |
| 5,346 | Dyspepsia | manual |
| 5,301 | Abdominal discomfort | manual |
| 4,726 | Eructation | manual |
| 4,342 | Abdominal distension | manual |
| 3,693 | Gastrointestinal disorder | manual |
| 3,200 | Flatulence | manual |
| 3,174 | Gastrooesophageal reflux disease | manual |
| 2,792 | Increased appetite | regla ⚠️ |
| 1,841 | Feeding disorder | regla ⚠️ |
| 1,498 | Food craving | regla ⚠️ |
| 1,281 | Dry mouth | regla ⚠️ |
| 877 | Hypophagia | regla ⚠️ |
| 805 | Gastrointestinal hypomotility | regla ⚠️ |
| 796 | Dysphagia | regla ⚠️ |
| 721 | Retching | regla ⚠️ |
| 634 | Gastritis | regla ⚠️ |
| 630 | Hepatic enzyme increased | regla ⚠️ |
| 558 | Colitis | regla ⚠️ |
| 546 | Diverticulitis | regla ⚠️ |
| 536 | Haematochezia | regla ⚠️ |
| 513 | Appetite disorder | regla ⚠️ |
| 471 | Gastrointestinal sounds abnormal | regla ⚠️ |
| 468 | Thirst | regla ⚠️ |
| 439 | Frequent bowel movements | regla ⚠️ |
| 429 | Hepatic steatosis | regla ⚠️ |
| 428 | Eating disorder | regla ⚠️ |
| 415 | Gastrointestinal pain | regla ⚠️ |

## Neuropsiquiátrica

*37 términos · 58,257 filas · 30 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 8,760 | Headache | manual |
| 8,034 | Dizziness | manual |
| 4,023 | Anxiety | manual |
| 3,017 | Depression | manual |
| 2,691 | Insomnia | manual |
| 1,747 | Tremor | regla ⚠️ |
| 1,724 | Memory impairment | regla ⚠️ |
| 1,593 | Somnolence | regla ⚠️ |
| 1,569 | Depressed mood | manual |
| 1,499 | Cerebrovascular accident | regla ⚠️ |
| 1,440 | Loss of consciousness | regla ⚠️ |
| 1,419 | Gait disturbance | regla ⚠️ |
| 1,366 | Paraesthesia | regla ⚠️ |
| 1,350 | Suicidal ideation | manual |
| 1,321 | Migraine | regla ⚠️ |
| 1,250 | Syncope | regla ⚠️ |
| 1,236 | Hypoaesthesia | regla ⚠️ |
| 1,097 | Emotional distress | regla ⚠️ |
| 1,056 | Stress | regla ⚠️ |
| 1,006 | Confusional state | regla ⚠️ |
| 950 | Lethargy | regla ⚠️ |
| 932 | Neuropathy peripheral | regla ⚠️ |
| 917 | Taste disorder | regla ⚠️ |
| 886 | Dysgeusia | regla ⚠️ |
| 769 | Sleep disorder | regla ⚠️ |
| 736 | Brain fog | regla ⚠️ |
| 693 | Balance disorder | regla ⚠️ |
| 687 | Panic attack | regla ⚠️ |
| 662 | Nervousness | regla ⚠️ |
| 622 | Seizure | regla ⚠️ |
| 592 | Sleep disorder due to a general medical condition | regla ⚠️ |
| 490 | Presyncope | regla ⚠️ |
| 453 | Amnesia | regla ⚠️ |
| 451 | Irritability | regla ⚠️ |
| 412 | Sleep disorder due to general medical condition, insomnia type | regla ⚠️ |
| 408 | Mental disorder | regla ⚠️ |
| 399 | Sleep apnoea syndrome | regla ⚠️ |

## Cardiovascular

*14 términos · 15,022 filas · 14 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 1,747 | Hypertension | regla ⚠️ |
| 1,710 | Blood pressure increased | regla ⚠️ |
| 1,668 | Palpitations | regla ⚠️ |
| 1,524 | Hypotension | regla ⚠️ |
| 1,505 | Heart rate increased | regla ⚠️ |
| 1,097 | Myocardial infarction | regla ⚠️ |
| 1,055 | Atrial fibrillation | regla ⚠️ |
| 950 | Blood pressure decreased | regla ⚠️ |
| 927 | Cardiac disorder | regla ⚠️ |
| 794 | Tachycardia | regla ⚠️ |
| 634 | Pulmonary embolism | regla ⚠️ |
| 583 | Thrombosis | regla ⚠️ |
| 426 | Flushing | regla ⚠️ |
| 402 | Cardiac failure | regla ⚠️ |

## Infecciones

*12 términos · 11,853 filas · 12 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 3,254 | COVID-19 | regla ⚠️ |
| 1,524 | Influenza | regla ⚠️ |
| 1,424 | Pneumonia | regla ⚠️ |
| 963 | Sinusitis | regla ⚠️ |
| 775 | Sepsis | regla ⚠️ |
| 747 | Infection | regla ⚠️ |
| 700 | Influenza like illness | regla ⚠️ |
| 574 | Gastroenteritis viral | regla ⚠️ |
| 523 | Bronchitis | regla ⚠️ |
| 502 | Fungal infection | regla ⚠️ |
| 446 | Cellulitis | regla ⚠️ |
| 421 | Herpes zoster | regla ⚠️ |

## Oftalmológica

*7 términos · 11,142 filas · 4 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 4,252 | Visual impairment | manual |
| 2,725 | Vision blurred | manual |
| 1,280 | Cataract | regla ⚠️ |
| 1,032 | Optic ischaemic neuropathy | manual |
| 814 | Blindness | regla ⚠️ |
| 577 | Eye pain | regla ⚠️ |
| 462 | Eye disorder | regla ⚠️ |

## Pancreatobiliar

*7 términos · 8,542 filas · 3 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 3,485 | Pancreatitis | manual |
| 1,765 | Cholelithiasis | manual |
| 955 | Pancreatitis acute | manual |
| 661 | Cholecystitis | manual |
| 596 | Pancreatic carcinoma | regla ⚠️ |
| 569 | Gallbladder disorder | regla ⚠️ |
| 511 | Lipase increased | regla ⚠️ |

## Motilidad gastrointestinal

*3 términos · 8,187 filas · 0 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 5,412 | Impaired gastric emptying | manual |
| 1,856 | Intestinal obstruction | manual |
| 919 | Ileus | manual |

## SIN CLASIFICAR

*14 términos · 6,375 filas · 0 por regla*

| Filas | Término | Origen |
|---:|---|---|
| 506 | Wheezing | - |
| 500 | Feeling cold | - |
| 492 | Road traffic accident | - |
| 481 | Disability | - |
| 476 | Product tampering | - |
| 474 | Dry eye | - |
| 472 | Feeling hot | - |
| 471 | Lymphadenopathy | - |
| 441 | Drug effect less than expected | - |
| 428 | Fluid retention | - |
| 428 | Allodynia | - |
| 421 | Inflammation | - |
| 393 | Hypokalaemia | - |
| 392 | Hiccups | - |
