# Señales de seguridad de los agonistas GLP-1 en FAERS

**De 351.600 notificaciones en bruto a un hallazgo defendible.** Un informe de
Power BI sobre las señales de seguridad de los agonistas del receptor GLP-1
—semaglutida, tirzepatida, dulaglutida, liraglutida y sus parientes, las
moléculas de Ozempic, Wegovy, Mounjaro y Trulicity— junto con el pipeline que lo
alimenta y las comprobaciones que mantienen honesta cada cifra.

[![CI](https://github.com/dnarram/faers-glp1-safety-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/dnarram/faers-glp1-safety-signals/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-336791)
![Power BI](https://img.shields.io/badge/Power%20BI-report-F2C811)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

*Read in English: [README.md](README.md)*

![La página Señal del informe](docs/img/report/03_senal.png)

## El hallazgo

> El ruido de la notificación espontánea esconde la señal. Cuando se separa,
> aparece — y no está donde se cuenta, sino donde se compara.

| Paso | Qué dicen los datos |
|---|---|
| **1. El volumen se dispara** | 23.799 casos en 2021, 97.063 en 2025: +308 % |
| **2. Pero el volumen es ruidoso** | Uno de cada seis casos —51.802, el 16,1 %— no describe ninguna reacción adversa, solo un problema de manejo. El 46,3 % no dice para qué se tomaba el fármaco |
| **3. Separado el ruido, el perfil es el esperado** | La náusea encabeza con 35.022 casos. Sin separar, el titular sería un error de dosificación (35.356) |
| **4. Contar no encuentra lo raro** | La neuropatía óptica isquémica (NAION) ocupa el puesto 139 de 8.397 términos |
| **5. Comparar sí, y seis trimestres antes** | Frente a la línea base de cada molécula, NAION × semaglutida da **5,85×** (874 casos). El cribado la marca en 2023Q3 con cinco casos; el PRAC de la EMA abre su revisión en 2025Q1 |

Solo dos celdas sobreviven a la corrección: NAION × semaglutida y tiroidea ×
liraglutida (2,43×). Ambas coinciden con preocupaciones regulatorias
documentadas que no entraron en el cálculo.

**Lo que esto no es.** FAERS cuenta notificaciones, no pacientes, y carece de
denominador de exposición. Un ROR mide desproporción de *notificación*, no
riesgo; un valor bajo no es protección; una señal es una hipótesis, nunca
causalidad. Nada de este repositorio es consejo médico.

## El informe

Seis páginas, un argumento. [`report/Naranjo_David_TrabajoPBI.pbix`](report/) se
abre sin conexión —los datos están importados— y
[`report/Naranjo_David_TrabajoPBI.pdf`](report/Naranjo_David_TrabajoPBI.pdf) es
el documento explicativo.

| | |
|---|---|
| **Resumen** — la tesis, cinco KPI y el argumento en cinco pasos<br><br>![Resumen](docs/img/report/01_resumen.png) | **Ruido** — qué se notifica de verdad<br><br>![Ruido](docs/img/report/02_ruido.png) |
| **Señal** — de la frecuencia a la desproporción<br><br>![Señal](docs/img/report/03_senal.png) | **Contexto** — por qué las moléculas no son comparables sin corregir<br><br>![Contexto](docs/img/report/04_contexto.png) |
| **Portada** — alcance, procedencia y método<br><br>![Portada](docs/img/report/00_portada.png) | **Detalle** — una fila por caso y reacción, destino del drillthrough<br><br>![Detalle](docs/img/report/05_detalle.png) |

Menú de navegación en todas las páginas, segmentaciones en pantalla, 24 filtros
ocultos, una pareja de marcadores que enseña lo que un filtro oculto quita, y
drillthrough desde puntos, barras y filas de matriz hacia la página de detalle.
Página a página: [`docs/report_pages.md`](docs/report_pages.md) (en inglés).

## Cómo funciona

```mermaid
flowchart LR
    A["Extractos trimestrales de FAERS<br/>22 trimestres · 1,5 GB comprimidos"] --> B["Staging<br/>PostgreSQL · todo como texto"]
    B --> C["Esquema curado<br/>solo casos GLP-1"]
    C --> E["Power Query<br/>deduplicación · casos anulados · molécula principal"]
    D["CSV de referencia<br/>mapa de reacciones · hitos · tablas de códigos"] --> E
    E --> F["Esquema en estrella<br/>2 hechos · 8 dimensiones · calendario"]
    F --> G["47 medidas DAX"]
    G --> H["Informe<br/>6 páginas"]
```

| Fase | Dónde | Qué ocurre |
|---|---|---|
| **Descarga** | `scripts/01_download_faers.py` | Baja cada ZIP trimestral y lo extrae de forma atómica. `data/raw/_download_manifest.csv` registra la URL exacta de cada trimestre |
| **Staging** | `scripts/02_load_staging.py` | Lee las cabeceras fichero a fichero —FAERS cambia el diseño entre trimestres— y carga cada columna como `text` |
| **Selección** | `sql/03_extract_glp1.sql` | Conserva los casos que nombran una molécula o marca GLP-1. Selecciona y proyecta; no desnormaliza |
| **Modelo** | Power Query y el modelo de Power BI | Se queda con la última versión de cada caso (351.600 → 322.358), retira los casos anulados (→ **321.944**), resuelve una molécula principal por caso y combina las tablas de referencia en un esquema en estrella |
| **Medidas** | DAX | 47 medidas en siete carpetas: inteligencia de tiempo, el hallazgo de uso del producto por inclusión–exclusión, un ROR intra-clase con el intervalo de Woolf y ese mismo ROR relativo a la línea base de cada molécula |
| **Informe** | `report/` | Seis páginas sobre el tema DNR (`brand/DNR_PowerBI_Theme.json`) |

Todo el pipeline es un solo comando, recorre los 22 trimestres uno a uno y puede
relanzarse tras una interrupción sin duplicar ningún trimestre.

## Cada cifra se comprueba

En este tipo de trabajo una cifra errónea rara vez da error: parece plausible.
Por eso las comprobaciones forman parte del proyecto.

- **Cada cifra documentada tiene una sola definición.** [`docs/figures.toml`](docs/figures.toml)
  declara cada número citado en la documentación con el SQL que lo obtiene.
  `scripts/verify_figures.py --all` vuelve a calcular las 56 contra PostgreSQL;
  la parte que no necesita base de datos corre en pre-commit y en CI.
- **Los cocientes deben compartir población y los documentos deben seguir
  llevando sus cifras.** El mismo arnés impone ambas reglas.
- **El modelo se comparó con la base de datos caso a caso**: el conjunto de
  casos, cada columna, las reacciones, los desenlaces, la molécula, el rol y la
  indicación.
- **El informe se concilió con sus propios datos**: 121 cifras leídas de las
  páginas exportadas, sin discrepancias.
- **82 tests** cubren los modos de fallo del pipeline: un fichero sin cabecera
  leído como si la tuviera, una extracción interrumpida dada por terminada, un
  trimestre cargado dos veces.

Lo que las comprobaciones encontraron y lo que sigue abierto está escrito, no
escondido: *Known limitations* en [`docs/transformations.md`](docs/transformations.md).

## Primeros pasos

### Abrir el informe

Descarga [`report/Naranjo_David_TrabajoPBI.pbix`](report/) y ábrelo con un
Power BI Desktop reciente. En Desktop los botones se accionan con
**Ctrl + clic**. Más detalles en [`report/README.md`](report/README.md).

### Reproducir los datos

Requisitos: [uv](https://docs.astral.sh/uv/), PostgreSQL 18 y unos 2 GB de disco
libre.

```bash
uv sync --extra dev
pre-commit install

cp .env.example .env          # edítalo si tu usuario o puerto son otros
createdb faers
export PGDSN="postgresql://$(whoami)@localhost:5432/faers"

./run_pipeline.sh             # horas; en macOS, anteponer: caffeinate -i
```

> **No relances a mano un trimestre que ya esté en `faers_glp1`.** El esquema
> curado solo admite altas y no es idempotente por fila. El script lo impide;
> los pasos manuales, no.

### Llevar los datos a Power BI

Power BI Desktop funciona en Windows. Si PostgreSQL está en otra máquina, se
vuelca el esquema curado y se restaura en un PostgreSQL local junto a Power BI:
el informe se conecta a `localhost` y ninguna base de datos queda expuesta en la
red.

```bash
pg_dump -Fp --schema=faers_glp1 "$PGDSN" > faers_glp1.sql   # donde están los datos
createdb faers && psql -d faers -f faers_glp1.sql           # junto a Power BI
```

### Verificar

```bash
uv run pytest
uv run ruff check . && uv run mypy
uv run scripts/verify_figures.py --all       # necesita PGDSN
pre-commit run --all-files
```

## Estructura del repositorio

```
report/      el informe de Power BI y su documento explicativo
src/         la lógica del pipeline (descarga, staging, arnés de cifras)
scripts/     puntos de entrada, numerados en orden de ejecución
sql/         pasos SQL numerados, ejecutados con psql
tests/       pytest
data/        external/ está versionado; raw/ y curated/ no
docs/        la documentación viva y el manifiesto de cifras
brand/       el tema de Power BI
```

La documentación técnica de `docs/` está en inglés; el informe y su documento
explicativo, en español.

## Datos y licencias

- **FAERS** — FDA Adverse Event Reporting System, extractos ASCII trimestrales,
  dominio público: <https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html>.
  Ventana 2021Q1–2026Q2. Los extractos son demasiado grandes para versionarlos;
  `data/raw/_download_manifest.csv` es el registro de procedencia.
- **Tablas de referencia** en `data/external/` — tablas de códigos de FAERS
  transcritas de la documentación de la FDA, hitos de aprobación de la FDA y
  actuaciones del PRAC de la EMA (cada fila con su URL oficial) y una agrupación
  clínica de los términos de reacción. Esa agrupación es propia; **no** es MedDRA.
- **Código** — [MIT](LICENSE). El nombre y el logotipo DNR que aparecen en el
  informe no están cubiertos por esa licencia.

## Autor

David Naranjo Ramírez — trabajo final del módulo de Power BI, Máster en Data
Science.
