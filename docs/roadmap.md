# Roadmap

## 0.1 (this release)
Canonical schema, tolerant normalisation, Zenodo discovery and download, GeoParquet and DuckDB I/O,
profile, comparison, exposure table, CLI, synthetic data, notebook, CI.

## 0.2
- Run on real EUBUCCO files for three or four countries and publish the findings (figures, not data).
- Replace the density proxy by the GHSL Degree of Urbanisation.
- Run the Overture adapter on pilot areas (release name as a parameter) and add a Microsoft adapter.

## 0.3
- Accuracy against an authoritative open reference in countries where one exists (cadastre or
  topographic database), instead of agreement between open datasets only.
- Tile-based comparison with DuckDB spatial for country-sized inputs.
- Seismic exposure with a real hazard model (for example ESHM20) and a documented licence check.

## Later
- A small dashboard (Streamlit) on top of the profile and comparison outputs.
- H3 aggregation for map-ready outputs.
- A short write-up of the method.
