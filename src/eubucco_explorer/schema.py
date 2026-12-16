"""Canonical building schema and tolerant normalisation of raw datasets.

Raw open building datasets name their columns differently and may change between releases.
Instead of hard-coding one layout, a column resolver maps aliases to a canonical schema and
reports what it found, so that a schema drift fails loudly (missing geometry) or is visible
(attribute not found) rather than silently producing empty statistics.
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from .constants import CRS_STORAGE

CANONICAL_COLUMNS = [
    "building_id",
    "height_m",
    "construction_year",
    "building_type",
    "source",
    "country",
    "geometry",
]
BUILDING_TYPES = ("residential", "non_residential", "unknown")

ALIASES: dict[str, list[str]] = {
    "building_id": ["building_id", "id", "bid", "osm_id", "fid"],
    "height_m": ["height_m", "height", "building_height", "building:height"],
    "construction_year": ["construction_year", "age", "year", "year_built", "start_year"],
    "building_type": ["building_type", "type", "class", "use", "building"],
}

MAX_HEIGHT_M = 1000.0
YEAR_RANGE = (1000, 2100)

TYPE_MAP: dict[str, str] = {
    "residential": "residential",
    "house": "residential",
    "detached": "residential",
    "semidetached_house": "residential",
    "terrace": "residential",
    "apartments": "residential",
    "dwelling": "residential",
    "bungalow": "residential",
    "non_residential": "non_residential",
    "non-residential": "non_residential",
    "commercial": "non_residential",
    "industrial": "non_residential",
    "retail": "non_residential",
    "office": "non_residential",
    "public": "non_residential",
    "civic": "non_residential",
    "agricultural": "non_residential",
    "education": "non_residential",
    "medical": "non_residential",
    "religious": "non_residential",
    "warehouse": "non_residential",
    "service": "non_residential",
}


class SchemaError(ValueError):
    """Raised when a raw dataset cannot be mapped to the canonical schema."""


def resolve_columns(
    columns: list[str], aliases: dict[str, list[str]] | None = None
) -> dict[str, str | None]:
    """Map each canonical attribute to the first matching raw column (case-insensitive)."""
    aliases = aliases or ALIASES
    lowered = {c.lower(): c for c in columns}
    used: set[str] = set()
    mapping: dict[str, str | None] = {}
    for canonical, candidates in aliases.items():
        found = None
        for cand in candidates:
            raw = lowered.get(cand.lower())
            if raw is not None and raw not in used:
                found = raw
                break
        if found:
            used.add(found)
        mapping[canonical] = found
    return mapping


def _clean_height(values: pd.Series) -> pd.Series:
    h = pd.to_numeric(values, errors="coerce")
    h = h.where((h > 0) & (h <= MAX_HEIGHT_M))
    return h.astype("float32")


def _clean_year(values: pd.Series) -> pd.Series:
    y = pd.to_numeric(values, errors="coerce")
    y = y.where((y >= YEAR_RANGE[0]) & (y <= YEAR_RANGE[1]))
    return y.round().astype("Int16")


def _clean_type(values: pd.Series) -> pd.Series:
    t = values.astype("string").str.lower().str.strip().map(TYPE_MAP).fillna("unknown")
    return pd.Categorical(t.astype(object), categories=list(BUILDING_TYPES))


def normalize(
    gdf: gpd.GeoDataFrame,
    *,
    source: str,
    country: str | None = None,
    mapping: dict[str, str | None] | None = None,
    assume_crs: str | None = None,
) -> gpd.GeoDataFrame:
    """Return a canonical GeoDataFrame (EPSG:4326, canonical columns and dtypes).

    ``mapping`` overrides the alias resolver; the mapping actually used is kept in
    ``result.attrs["column_mapping"]`` for traceability.
    """
    if gdf.crs is None:
        if assume_crs is None:
            raise SchemaError("input has no CRS: pass assume_crs=... explicitly (never guessed)")
        gdf = gdf.set_crs(assume_crs)
    geom_ok = (
        gdf.geometry.notna()
        & ~gdf.geometry.is_empty
        & gdf.geom_type.isin(["Polygon", "MultiPolygon"])
    )
    if not geom_ok.any():
        raise SchemaError("no polygonal geometry found in the input")
    gdf = gdf.loc[geom_ok]

    used = resolve_columns([c for c in gdf.columns if c != gdf.geometry.name])
    if mapping:
        used.update(mapping)
    n = len(gdf)
    out = pd.DataFrame(index=gdf.index)
    out["building_id"] = (
        gdf[used["building_id"]].astype(str)
        if used.get("building_id")
        else pd.Series([f"{source}-{i}" for i in range(n)], index=gdf.index)
    )
    out["height_m"] = (
        _clean_height(gdf[used["height_m"]]) if used.get("height_m") else np.float32(np.nan)
    )
    out["construction_year"] = (
        _clean_year(gdf[used["construction_year"]])
        if used.get("construction_year")
        else pd.array([pd.NA] * n, dtype="Int16")
    )
    out["building_type"] = (
        _clean_type(gdf[used["building_type"]])
        if used.get("building_type")
        else pd.Categorical(["unknown"] * n, categories=list(BUILDING_TYPES))
    )
    out["source"] = source
    out["country"] = country or ""
    result = gpd.GeoDataFrame(
        out, geometry=gdf.geometry.to_crs(CRS_STORAGE).values, crs=CRS_STORAGE
    )
    result = result[CANONICAL_COLUMNS].reset_index(drop=True)
    result.attrs["column_mapping"] = used
    return result
