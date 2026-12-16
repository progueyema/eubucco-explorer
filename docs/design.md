# Design decisions

Short architecture decision records (ADR). Each one states the choice, the reason and the cost.

## 1. GeoParquet as the working format, DuckDB for attribute-only questions
- **Choice**: convert raw layers to GeoParquet (zstd, bbox covering column) and answer
  attribute questions (completeness) with DuckDB without loading geometries.
- **Why**: a country has millions of buildings; columnar storage plus predicate pushdown keeps
  memory low, and the files are readable by most geospatial tools.
- **Cost**: one conversion step before analysis.

## 2. Two coordinate systems, with a strict rule
- **Choice**: store in EPSG:4326 (portable), compute every area and distance in EPSG:3035
  (equal-area, Europe-wide).
- **Why**: areas computed in degrees are wrong; a single equal-area CRS makes countries
  comparable.
- **Cost**: a reprojection per computation. Round-trip errors are ~1e-9 m, but they matter for
  thresholds (see 6).

## 3. A tolerant schema resolver instead of a hard-coded layout
- **Choice**: aliases map raw column names to a canonical schema; the mapping used is kept in
  `result.attrs["column_mapping"]`; a missing geometry or CRS raises, a missing attribute does not.
- **Why**: open datasets change layout between releases. The package must not depend on a
  layout that was never verified, and must make drift visible instead of returning empty statistics.
- **Cost**: aliases need maintenance; override with `mapping=` when a release changes.

## 4. Zenodo files discovered at run time
- **Choice**: read the file list from the Zenodo API, select by country (ISO-2, ISO-3 or name),
  refuse zero or several matches, verify MD5, resume interrupted downloads.
- **Why**: file names were not assumed. A wrong silent download is worse than an explicit error.

## 5. A density proxy before the official degree of urbanisation
- **Choice**: classify buildings by the number of centroids per 1 km cell (rural / suburban / urban).
- **Why**: the JRC shows that completeness depends on urbanisation; a self-contained proxy keeps the
  pipeline dependency-free. It is a proxy, not a standard classification.
- **Next**: use the GHSL Degree of Urbanisation (roadmap).

## 6. Comparison by dissolved intersection, with a numeric tolerance
- **Choice**: for each building of A, intersect with the *union* of the buildings of B that touch it,
  so overlapping polygons of B are not counted twice; report an area-weighted coverage and the share of
  matched buildings (coverage ≥ threshold, with a 1e-9 tolerance).
- **Why**: this follows the JRC geometric comparison. The tolerance comes from a real failure: after a
  projection round trip, a building covered exactly at the threshold measured 0.4999999999.
- **Limit**: coverage is not accuracy. Neither dataset is the truth (see `methodology.md`).

## 7. Network code is separated from logic that can be tested offline
- **Choice**: the Overture query is a pure function; execution is isolated and excluded from the
  offline tests; Zenodo access takes an injectable HTTP client.
- **Why**: the test suite and the CI never need the internet.

## 8. Synthetic data is a first-class citizen
- **Choice**: `eubucco-explorer sample` generates a pair of datasets and a hazard raster.
- **Why**: anyone can run the full pipeline and the notebook in a minute. Tests assert properties the
  demo claims (completeness grows with density).
- **Limit**: synthetic data is not a model of real buildings; results on it demonstrate the method only.

## 9. "Unknown" is a result
- **Choice**: exposure tables keep an explicit `unknown` band for missing age or height.
- **Why**: the share of unknown measures what the dataset cannot say about exposure.
