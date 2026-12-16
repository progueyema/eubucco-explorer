"""Vector and GeoParquet I/O."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd

BBox = tuple[float, float, float, float]
VECTOR_SUFFIXES = {".gpkg", ".geojson", ".shp", ".fgb", ".json"}
PARQUET_SUFFIXES = {".parquet", ".geoparquet"}


def read_vector(
    path: str | Path,
    *,
    layer: str | None = None,
    bbox: BBox | None = None,
    columns: list[str] | None = None,
) -> gpd.GeoDataFrame:
    """Read any OGR-readable file with pyogrio; ``bbox`` is pushed down to the driver."""
    return gpd.read_file(path, layer=layer, bbox=bbox, columns=columns, engine="pyogrio")


def write_geoparquet(
    gdf: gpd.GeoDataFrame,
    path: str | Path,
    *,
    compression: str = "zstd",
    row_group_size: int = 100_000,
) -> Path:
    """Write GeoParquet 1.1 with a bbox covering column (enables spatial predicate pushdown)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_parquet(
        path,
        compression=compression,
        index=False,
        row_group_size=row_group_size,
        write_covering_bbox=True,
    )
    return path


def read_geoparquet(
    path: str | Path, *, bbox: BBox | None = None, columns: list[str] | None = None
) -> gpd.GeoDataFrame:
    """Read GeoParquet; falls back to an in-memory filter when no covering column exists."""
    if bbox is None:
        return gpd.read_parquet(path, columns=columns)
    try:
        return gpd.read_parquet(path, columns=columns, bbox=bbox)
    except (ValueError, NotImplementedError):
        gdf = gpd.read_parquet(path, columns=columns)
        return gdf.cx[bbox[0] : bbox[2], bbox[1] : bbox[3]]


def read_any(path: str | Path, **kwargs) -> gpd.GeoDataFrame:
    """Dispatch on the file extension."""
    suffix = Path(path).suffix.lower()
    if suffix in PARQUET_SUFFIXES:
        return read_geoparquet(path, **kwargs)
    if suffix in VECTOR_SUFFIXES:
        return read_vector(path, **kwargs)
    raise ValueError(f"unsupported file type: {suffix!r}")
