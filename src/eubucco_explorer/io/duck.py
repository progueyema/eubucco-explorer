"""DuckDB aggregations on GeoParquet attribute columns, without loading geometries.

For a country-sized file (millions of buildings) reading only the attribute columns through
DuckDB is much cheaper than loading the full GeoDataFrame.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


def _literal(path: str | Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def attribute_completeness(path: str | Path) -> pd.Series:
    """Share of buildings with a known height, construction year and building type."""
    sql = f"""
        SELECT count(*) AS n_buildings,
               count(height_m) AS height_m,
               count(construction_year) AS construction_year,
               count(*) FILTER (WHERE building_type <> 'unknown') AS building_type
        FROM read_parquet({_literal(path)})
    """
    row = duckdb.connect().execute(sql).fetchdf().iloc[0]
    n = float(row["n_buildings"])
    out = {"n_buildings": int(n)}
    for col in ("height_m", "construction_year", "building_type"):
        out[col] = float(row[col]) / n if n else float("nan")
    return pd.Series(out)
