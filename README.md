# EUBUCCO Explorer

[![CI](https://github.com/progueyema/eubucco-explorer/actions/workflows/ci.yml/badge.svg)](https://github.com/progueyema/eubucco-explorer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![License](https://img.shields.io/badge/code-MIT-green)

Reproducible profiling, benchmarking and exposure analysis of open European building datasets, starting from
[EUBUCCO](https://eubucco.com).

## Why this project

Open building datasets (EUBUCCO, OpenStreetMap, Overture Maps, Microsoft's ML footprints) are increasingly used
to model exposure to natural hazards, but they differ in completeness, geometry and attributes. A study by the
European Commission's Joint Research Centre concludes that no single dataset is best on every criterion, and
that completeness grows from rural to urban areas. This project makes those differences **measurable and
reproducible**, with a pipeline that anyone can run, offline, in a minute.

## What it does

| Capability | Module | Command |
| --- | --- | --- |
| Discover and download a country file from Zenodo (resume, checksum) | `io/zenodo.py` | `fetch` |
| Normalise any raw layer to one canonical schema, GeoParquet output | `schema.py`, `io/readers.py` | `convert` |
| Profile: attribute completeness by density class, geometry quality flags | `metrics/profile.py` | `profile` |
| Compare two datasets (JRC-style geometric intersection) | `metrics/compare.py` | `compare` |
| Tabulate the building stock by hazard class, period and height | `exposure/hazard.py` | `exposure` |
| Overture Maps buildings adapter (experimental) | `sources/overture.py` | |
| Synthetic data for demos, tests and CI | `synthetic.py` | `sample` |

```mermaid
flowchart LR
  Z[Zenodo API] -->|fetch: discovery, resume, MD5| R[raw files]
  R -->|convert: schema resolver| C[(canonical GeoParquet)]
  O[Overture adapter] --> C
  C --> P[profile]
  C --> K[compare]
  C --> E[exposure]
  H[hazard raster] --> E
  P --> REP[report.md and figures]
```

## Quickstart (offline, no download)

```bash
git clone https://github.com/progueyema/eubucco-explorer.git
cd eubucco-explorer
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

make demo          # synthetic data, then profile, compare and exposure
```

Or step by step:

```bash
eubucco-explorer sample --out-dir data/sample
eubucco-explorer profile data/sample/eubucco_like.parquet --out reports/demo
eubucco-explorer compare data/sample/eubucco_like.parquet data/sample/variant_like.parquet
eubucco-explorer exposure data/sample/eubucco_like.parquet data/sample/pga.tif
```

The notebook [`notebooks/01_quickstart.ipynb`](notebooks/01_quickstart.ipynb) walks through the same steps with figures.

Example output on **synthetic** data (it demonstrates the method, not real buildings):

| density class | buildings | height known | construction year known | type known |
| --- | ---: | ---: | ---: | ---: |
| rural | 2,883 | 15.7 % | 5.3 % | 24.8 % |
| urban | 5,117 | 85.5 % | 45.7 % | 64.5 % |

In the comparison of two synthetic datasets, 43.8 % of the area is covered in rural cells against 79.6 % in urban cells.

## Using real data

```bash
eubucco-explorer fetch --list                     # files of the Zenodo record, discovered at run time
eubucco-explorer fetch PT --dest data/raw
eubucco-explorer convert data/raw/<file> data/processed/pt.parquet --source eubucco --country PT
eubucco-explorer profile data/processed/pt.parquet --out reports/pt
```

### Assumptions that were not verified against the real files

This project was developed and tested **without access to Zenodo**: every test runs on synthetic data. The code is
written so that these points fail loudly rather than silently, but check them on your first run.

1. **File names** of the record are not assumed: they are listed from the Zenodo API and selected by country
   (ISO-2, ISO-3 or English name). If zero or several files match, the command stops and prints the available names.
2. **Column names**: an alias resolver maps them (`height`, `age`, `type`, ...). The mapping used is printed by
   `convert`. If a release renames a column, pass a `mapping` to `schema.normalize`.
3. **Coordinate system**: the file must declare one; otherwise use `--assume-crs`. It is never guessed.
4. **Multi-layer files**: `read_vector` accepts a `layer` argument; the CLI reads the default layer.
5. **Version**: the default record is EUBUCCO v0.1 (2022). A newer record may exist: change `ZENODO_RECORD_ID`
   in `constants.py`.
6. **Overture**: the adapter needs a release name (for example `2025-10-22.0`) and network access; its query builder is
   unit-tested, its execution is not part of the offline tests.

## Design choices

The reasons and the costs are written down in [`docs/design.md`](docs/design.md). In short:

- **GeoParquet + DuckDB**: attribute questions are answered without loading geometries.
- **Two coordinate systems with a strict rule**: store in EPSG:4326, compute every area in the equal-area EPSG:3035.
- **A tolerant schema resolver** instead of a hard-coded layout, because open datasets change between releases.
- **Comparison by dissolved intersection** so that overlapping polygons are never counted twice, with a numeric
  tolerance that comes from a real failure found by the tests (a projection round trip turns 0.5 into 0.4999999999).
- **"Unknown" is a result**: exposure tables keep an explicit band for missing age or height.

Metric definitions and their limits are in [`docs/methodology.md`](docs/methodology.md).

## Project layout

```
src/eubucco_explorer/
  schema.py        canonical schema, alias resolver, normalisation
  constants.py     CRS, countries (ISO-2/ISO-3), density classes
  io/              zenodo.py, readers.py (GeoParquet), duck.py (DuckDB)
  metrics/         density.py, profile.py, compare.py
  exposure/        hazard.py (raster sampling, exposure table)
  sources/         overture.py
  synthetic.py     synthetic datasets and hazard raster
  report.py        Markdown report and figures
  cli.py           Typer command line
tests/             65 offline tests (pytest)
notebooks/         quickstart notebook, executed in the test suite
docs/              design, methodology, data licensing, roadmap
```

## Quality

- 65 offline tests, including tests on known geometries (a half overlap measures exactly 0.5), resumable download
  with mocked HTTP, and a test that executes the notebook from top to bottom.
- `ruff` for linting and formatting; GitHub Actions runs both and the tests on Python 3.11 and 3.12.
- `make lint`, `make test`, `make demo`.

## Limitations

- **Coverage is agreement, not accuracy.** Two datasets can agree and both be wrong; definitions and dates differ.
- The density classes are a proxy for the degree of urbanisation, with illustrative thresholds.
- Pairwise comparison runs in memory: use pilot areas or tiles for country-sized inputs.
- Synthetic results demonstrate the method only.

## Roadmap

See [`docs/roadmap.md`](docs/roadmap.md): real runs on several countries, the GHSL Degree of Urbanisation,
accuracy against authoritative open data, tile-based comparison, a real seismic hazard model.

## Data, licences and credits

- **Code**: MIT. **No third-party data is included or redistributed**; `data/` is ignored by git.
- Datasets keep their own licences (EUBUCCO is mostly ODbL; OpenStreetMap-derived data is ODbL), see
  [`docs/data-licensing.md`](docs/data-licensing.md). This is practical information, not legal advice.
- EUBUCCO: Milojevic-Dupont et al., 2023, *Scientific Data*, <https://doi.org/10.1038/s41597-023-02040-2>;
  data on Zenodo, record 7225259.
- Method inspired by the JRC comparison of open building datasets: Minghini, Thabit Gonzalez and Gabrielli (2024),
  <https://doi.org/10.5194/isprs-archives-XLVIII-4-W12-2024-97-2024>, and the JRC study of their semantic attributes
  (<https://doi.org/10.3390/ijgi15060252>).
