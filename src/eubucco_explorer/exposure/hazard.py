"""Attach a raster hazard value (for example a PGA grid) to buildings and build exposure tables."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from ..constants import CRS_AREA

AGE_BINS = (0, 1945, 1970, 1990, 2010, 2100)
HEIGHT_BINS = (0, 6, 12, 24, 1000)


def sample_raster(gdf: gpd.GeoDataFrame, raster_path: str | Path, *, band: int = 1) -> pd.Series:
    """Value of ``band`` at each building centroid; NaN where the raster has no data."""
    try:
        import rasterio
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "install the 'seismic' extra: pip install 'eubucco-explorer[seismic]'"
        ) from exc
    with rasterio.open(raster_path) as src:
        pts = gdf.geometry.to_crs(src.crs).centroid
        x, y = pts.x.to_numpy(), pts.y.to_numpy()
        left, bottom, right, top = src.bounds
        inside = (
            (x >= left) & (x <= right) & (y >= bottom) & (y <= top)
        )  # outside -> NaN, never nodata
        values = np.full(len(gdf), np.nan)
        if inside.any():
            sampled = src.sample(
                list(zip(x[inside], y[inside], strict=True)), indexes=band, masked=True
            )
            values[inside] = [np.nan if np.ma.is_masked(v[0]) else float(v[0]) for v in sampled]
    return pd.Series(values, index=gdf.index, name="hazard")


def exposure_table(
    gdf: gpd.GeoDataFrame,
    hazard: pd.Series,
    *,
    hazard_bins: list[float],
    age_bins: tuple[int, ...] = AGE_BINS,
    height_bins: tuple[int, ...] = HEIGHT_BINS,
) -> pd.DataFrame:
    """Building count and footprint area by hazard class, age band and height band.

    Unknown ages or heights are kept in an explicit ``unknown`` band rather than dropped: the share
    of unknown is itself a result (it measures what the dataset cannot say about exposure).
    """

    def banded(series: pd.Series, bins: tuple[int, ...] | list[float]) -> pd.Series:
        band = pd.cut(series.astype("float64"), bins=list(bins), right=False).astype(object)
        return band.where(series.notna(), "unknown").astype(str)

    area_m2 = gdf.geometry.to_crs(CRS_AREA).area
    df = pd.DataFrame(
        {
            "hazard_class": banded(hazard, hazard_bins),
            "age_band": banded(gdf["construction_year"], age_bins),
            "height_band": banded(gdf["height_m"], height_bins),
            "area_m2": area_m2,
        }
    )
    out = df.groupby(["hazard_class", "age_band", "height_band"], observed=True).agg(
        n_buildings=("area_m2", "size"), footprint_km2=("area_m2", lambda s: s.sum() / 1e6)
    )
    return out.reset_index()
