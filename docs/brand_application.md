# Brand application

The report follows the DNR identity system (brand manual v2.0). The manual and
the logo files are not redistributed in this repository; the Power BI theme that
encodes them is (`brand/DNR_PowerBI_Theme.json`). This file records how that system maps onto a pharmacovigilance dashboard
and — where the manual is silent — how the gaps were filled and verified.

## Why the manual is used as the authority

Every contrast ratio it publishes reproduces exactly when recomputed against the
WCAG 2.1 formula:

| Combination | Manual | Recomputed |
|---|---|---|
| `#162B43` on `#FAFAFA` | 13.77:1 | 13.77:1 |
| `#2C3E50` on `#FAFAFA` | 10.52:1 | 10.52:1 |
| `#B95319` on `#FAFAFA` | 4.66:1 | 4.66:1 |
| `#64748B` on `#FAFAFA` | 4.56:1 | 4.56:1 |

The logo files match too: `SimpleClaro.png` renders its structure at `#162743`
against the specified `#162B43`, the difference being antialiasing.

## Mode: light

Light, in two tones. The manual sanctions both modes and explicitly lists
dashboards under dark, but light was chosen because report screenshots go into
the written document, and the light palette carries the AAA ratios.

Manual §2 defines the light range as **`#FAFAFA` to `#E2E8F0`**, and the report
uses both ends of it: the page is `#E2E8F0`, the visuals sit on `#FAFAFA`. A
single tone for both left every card indistinguishable from the canvas, with only
a 1px border doing the work — and manual §6 bans the drop shadow that would
normally separate them. Two sanctioned tones give real elevation with no effect
at all.

Consequence, from manual §10: **only the *Claro* logo variants may be used**.
`SimpleOscuro` and `ComplejoOscuro` are archived on transparent backgrounds,
which invites exactly the misuse the manual flags. They are not used.

## Role of each colour

| Role | Colour | Where |
|---|---|---|
| Page canvas | `#E2E8F0` | the page and outspace — the ground cards sit on |
| Card surface | `#FAFAFA` | every visual background |
| Ink | `#162B43` | titles, KPI numbers |
| Body | `#2C3E50` | data labels, table values |
| Accent | `#B95319` | the focal series in every chart |
| Muted / "the rest" | `#64748B` | non-focal series, axis labels |
| Gridlines | `#E2E8F0` | recessive only, inside cards |
| Severity ramp | `#E29A5C` → `#B95319` → `#8C4516` | ordinal scales |

### Text on the page canvas is Antracita, never Slate

The two-tone canvas costs one combination, verified against the WCAG 2.1 formula
that reproduces the manual's own table exactly:

| Combination | Ratio | AA, normal text |
|---|---|---|
| `#162B43` on `#E2E8F0` | 11.66:1 | passes (AAA) |
| `#2C3E50` on `#E2E8F0` | 8.91:1 | passes (AAA) |
| `#64748B` on `#E2E8F0` | **3.86:1** | **fails** — large text only |
| `#B95319` on `#E2E8F0` | 3.95:1 | fails — large text only |

Gris Slate keeps its role for axis labels and non-focal series, because those
live **inside** a `#FAFAFA` card where it is 4.56:1. But any small text placed
directly on the page — the caveat footer above all — is **Antracita `#2C3E50`**.
Copper on the raw canvas is likewise for headings and rules, not body text.

## The header band

Every page opens with a 64px band, which is where the identity lives:

- `#FAFAFA` band on the `#E2E8F0` page — not a navy one. A dark band would
  require `SimpleOscuro`, which the report deliberately does not use.
- `SimpleClaro.png` left, at or above its 64px minimum, with the clear space of
  manual §11 (a margin equal to the diameter of the N's upper-right node).
- Page title in Inter Bold 20 `#162B43`; navigation buttons right.
- Closed by a 2px rule in `#B95319` — the one place copper is structural rather
  than a data mark.

## The one design decision the manual does not make

The manual specifies charts loosely: axes in Gris Slate, *"only the inflection
points carry the brand orange"*, background equal to canvas. It does not define a
**categorical** palette — and it turns out it should not, because it does not
have one. Running the palette validator:

- `#162B43` sits at OKLab lightness **0.284**, far outside the 0.43–0.77 band a
  series fill needs. Navy is **ink, never a bar** — consistent with the manual,
  where navy is for letters and headings.
- `#162B43` and `#64748B` both fail the chroma floor: they "read gray". The DNR
  palette is **accent-plus-structure**, not categorical. Manufacturing seven
  distinguishable hues from it would mean inventing colours the manual does not
  sanction.
- `#B95319` + `#64748B` passes every separation check — CVD ΔE 15.1 (protan),
  normal-vision ΔE 18.4, contrast ≥3:1. Slate's chroma FAIL is **by design**: it
  is the muted "everything else" and never carries identity on its own.
- The copper ramp is a **valid sequential scale**: lightness 0.745 → 0.564 →
  0.473, strictly monotonic.

### The resulting rule

> **Single series** wherever possible, in copper, no legend.
> **Highlight-vs-rest** where a comparison is needed: copper focal, slate rest,
> direct labels.
> **The copper ramp** where the scale is ordinal (severity, case profile).
> **Never** a seven-colour categorical chart — molecules go on an axis, not into
> colour.

That last rule improves the report independently of branding: the
molecule × indication matrix reads better with molecules on rows than as seven
coloured series.

## Semantics: orange means focus, not alarm

A pharmacovigilance dashboard tempts one to use orange for danger. Here copper is
the **brand accent for the focal series**, per manual §8. Severity is encoded by
the copper ramp instead — light `#E29A5C` to dark `#8C4516` — which is a genuine
ordinal scale rather than a second meaning for one colour. No colour outside the
manual was introduced, and no colour carries two meanings.

## Rules enforced by the theme file rather than by memory

`brand/DNR_PowerBI_Theme.json` encodes manual §6 (the golden rule of effects):
drop shadows off, visual borders a flat 1px `#E2E8F0`, no gradients, visual
backgrounds solid `#FAFAFA` on an `#E2E8F0` page. `dataColors` is ordered
copper-first so a single-series visual is copper by default and a two-series
visual is highlight-vs-rest with no manual styling. Ten colours appear in the
file and **all ten are from the manual**.

## Typography

Inter throughout — Bold for titles, Regular for body, per manual §7.

**Dependency worth stating in the documento explicativo:** Power BI renders with
fonts installed on the local machine. Without Inter installed it falls back
silently. The exported PDF embeds its fonts, so the written deliverable is safe;
a `.pbix` opened on a machine without Inter shows the fallback.

## Checked against the Do/Don't matrix (§12)

No radial gradients, glow, diffuse shadows or neon. No pure black `#000000`. No
dark-variant logo on the light canvas. Logo clear space per §11 — margin equal to
the diameter of the N's upper-right node. `SimpleClaro` for page headers,
`ComplejoClaro` for the cover only, both far above their minimum sizes (64px and
300px).
