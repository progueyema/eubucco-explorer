# Methodology

## Canonical schema
`building_id`, `height_m` (float32, 0 < h ≤ 1000), `construction_year` (Int16, 1000–2100),
`building_type` (`residential`, `non_residential`, `unknown`), `source`, `country`, `geometry`
(Polygon or MultiPolygon, EPSG:4326). Values outside the plausible ranges become missing;
non-polygonal geometries are dropped.

## Profile (`profile`)
- **Counts and area**: number of buildings and total footprint area (EPSG:3035).
- **Completeness**: share of buildings with a known height, construction year and building type,
  overall and by density class.
- **Geometry flags**: share of invalid geometries, share of exact duplicate geometries, median number
  of vertices, share of footprints larger than 5,000 m² (a possible sign of merged buildings; the
  threshold is illustrative).

## Density classes (`density_classes`)
Centroids per 1 km cell of the EPSG:3035 grid: `rural` < 100, `suburban` 100–1,000, `urban` ≥ 1,000 per km².
These thresholds are illustrative defaults and configurable. The classification is a proxy for the degree of
urbanisation, not the official one.

## Comparison (`compare`)
For two datasets over the same area:
1. counts and total areas;
2. `coverage_a_by_b` = area of A covered by the union of B divided by the area of A (and the reverse);
3. `matched_share_a` = share of A buildings with at least 50 % of their area covered by B.

Both datasets should be clipped to the same extent first; buildings outside the other dataset's extent
count as not covered.

## Exposure (`exposure_table`)
A raster value (for example a peak ground acceleration) is sampled at each building centroid; buildings
outside the raster get NaN. The table counts buildings and footprint area by hazard class, construction
period and height band, with an explicit `unknown` band.

## What these numbers do and do not mean
- Coverage is **agreement between two datasets**, not accuracy: both can be wrong or incomplete.
- Definitions differ (building parts, ruins, sheds, extensions), and so do dates: a low overlap can
  reflect different vintages.
- Attribute completeness says how often a value exists, not whether it is correct.
- A synthetic run only validates the method.
