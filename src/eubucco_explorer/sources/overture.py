"""Overture Maps buildings adapter (experimental).

The SQL is built by a pure function so that it can be unit-tested offline. Execution needs network
access (DuckDB httpfs, public S3 bucket) and a release name; it is NOT exercised by the offline test
suite. Check the current release name in the Overture documentation before running.
"""

from __future__ import annotations

import re

import geopandas as gpd
import pandas as pd
import shapely

from ..schema import normalize

S3_PATTERN = "s3://overturemaps-us-west-2/release/{release}/theme=buildings/type=building/*"
RELEASE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.\d+$")  # e.g. 2025-10-22.0
BBox = tuple[float, float, float, float]


def build_query(release: str, bbox: BBox, *, limit: int | None = None) -> str:
    """SQL selecting the buildings whose bounding box intersects ``bbox`` (lon/lat, EPSG:4326)."""
    if not RELEASE_RE.match(release):
        raise ValueError(f"unexpected release name {release!r} (expected like '2025-10-22.0')")
    xmin, ymin, xmax, ymax = (float(v) for v in bbox)
    if not (xmin < xmax and ymin < ymax):
        raise ValueError("bbox must be (xmin, ymin, xmax, ymax) with xmin < xmax and ymin < ymax")
    sql = (
        "SELECT id, height, num_floors, class, subtype, geometry\n"
        f"FROM read_parquet('{S3_PATTERN.format(release=release)}', hive_partitioning=1)\n"
        f"WHERE bbox.xmin <= {xmax} AND bbox.xmax >= {xmin} "
        f"AND bbox.ymin <= {ymax} AND bbox.ymax >= {ymin}"
    )
    return sql + (f"\nLIMIT {int(limit)}" if limit else "")


def fetch(
    release: str, bbox: BBox, *, limit: int | None = None
) -> gpd.GeoDataFrame:  # pragma: no cover
    """Run the query against the public bucket and return a raw GeoDataFrame (network needed)."""
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    df = con.execute(build_query(release, bbox, limit=limit)).fetchdf()
    return to_geodataframe(df)


def to_geodataframe(df: pd.DataFrame) -> gpd.GeoDataFrame:
    """Decode the WKB geometry column returned by DuckDB."""
    geoms = shapely.from_wkb(df["geometry"].map(bytes).to_numpy())
    return gpd.GeoDataFrame(df.drop(columns="geometry"), geometry=geoms, crs="EPSG:4326")


def normalize_overture(raw: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Canonical schema from a raw Overture layer (``class`` carries the building use)."""
    return normalize(raw, source="overture", mapping={"building_type": "class"})
