"""Synthetic building data for tests, demos and CI (no download needed).

The generator mimics two findings reported by the JRC for open building datasets:
completeness of attributes grows from rural to urban areas, and a second dataset can differ
from the first in coverage and geometry. It is NOT a model of real buildings.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely import box
from shapely.affinity import translate

from .constants import CRS_AREA

ORIGIN = (4_300_000.0, 3_000_000.0)  # an arbitrary point of the EPSG:3035 grid (central Europe)


def make_buildings(
    n: int = 5000, *, seed: int = 0, extent_m: float = 20_000.0, n_centers: int = 3
) -> gpd.GeoDataFrame:
    """EUBUCCO-like raw layer (columns id, height, age, type) in EPSG:3035."""
    rng = np.random.default_rng(seed)
    # cluster centres sit in the middle of 1 km cells, so that a dense core falls in one cell
    centers = (np.floor(rng.uniform(0.2, 0.8, size=(n_centers, 2)) * extent_m / 1000) + 0.5) * 1000
    n_urban = int(n * 0.7)
    pts_urban = np.vstack(
        [rng.normal(centers[i % n_centers], 250.0, size=(1, 2)) for i in range(n_urban)]
    )
    pts_rural = rng.uniform(0, extent_m, size=(n - n_urban, 2))
    pts = np.clip(np.vstack([pts_urban, pts_rural]), 0, extent_m)

    area = np.clip(rng.lognormal(mean=4.6, sigma=0.5, size=n), 25, None)  # ~100 m2 median
    big = rng.random(n) < 0.01
    area[big] *= rng.uniform(10, 40, size=big.sum())  # sheds, warehouses
    side = np.sqrt(area)
    x0, y0 = ORIGIN[0] + pts[:, 0], ORIGIN[1] + pts[:, 1]
    geoms = [
        box(x - s / 2, y - s / 2, x + s / 2, y + s / 2)
        for x, y, s in zip(x0, y0, side, strict=True)
    ]

    # local density drives both the height distribution and the missingness of attributes
    cell = np.floor(pts / 1000).astype(int)
    dens = (
        pd.DataFrame(cell, columns=["x", "y"])
        .groupby(["x", "y"])
        .transform("size")
        .to_numpy()
        .ravel()
    )
    urban = np.clip(dens / 1000.0, 0, 1)
    height = np.where(
        rng.random(n) < 0.15 + 0.7 * urban, 3 + rng.gamma(2.0, 2.5 + 6 * urban, n), np.nan
    )
    age = np.where(rng.random(n) < 0.05 + 0.4 * urban, rng.integers(1850, 2023, n), np.nan)
    kind = rng.choice(["residential", "commercial", "industrial", "house", "garage"], size=n)
    kind = np.where(rng.random(n) < 0.3 + 0.5 * urban, kind, None)
    return gpd.GeoDataFrame(
        {"id": [f"B{i:06d}" for i in range(n)], "height": height, "age": age, "type": kind},
        geometry=geoms,
        crs=CRS_AREA,
    )


def make_variant(
    base: gpd.GeoDataFrame,
    *,
    seed: int = 1,
    drop_rural: float = 0.45,
    drop_urban: float = 0.08,
    spurious: float = 0.03,
    shift_m: float = 1.5,
) -> gpd.GeoDataFrame:
    """A second 'dataset' derived from ``base``: shifted, partly missing, with false positives."""
    rng = np.random.default_rng(seed)
    cent = base.geometry.centroid
    cell = pd.DataFrame({"x": (cent.x // 1000).astype(int), "y": (cent.y // 1000).astype(int)})
    dens = cell.groupby(["x", "y"]).transform("size").to_numpy().ravel()
    p_drop = np.where(dens >= 100, drop_urban, drop_rural)
    keep = rng.random(len(base)) >= p_drop
    kept = base.loc[keep].copy()
    dx, dy = rng.normal(0, shift_m, len(kept)), rng.normal(0, shift_m, len(kept))
    kept["geometry"] = [
        translate(g, xoff=a, yoff=b) for g, a, b in zip(kept.geometry, dx, dy, strict=True)
    ]
    n_sp = int(len(base) * spurious)
    xs = rng.uniform(ORIGIN[0], ORIGIN[0] + 20_000, n_sp)
    ys = rng.uniform(ORIGIN[1], ORIGIN[1] + 20_000, n_sp)
    extra = gpd.GeoDataFrame(
        {"id": [f"S{i}" for i in range(n_sp)], "height": np.nan, "age": np.nan, "type": None},
        geometry=[box(x, y, x + 9, y + 9) for x, y in zip(xs, ys, strict=True)],
        crs=CRS_AREA,
    )
    out = pd.concat([kept, extra], ignore_index=True)
    out["height"] = np.nan  # an ML-derived footprint layer carries no attributes
    out["age"] = np.nan
    out["type"] = None
    return gpd.GeoDataFrame(out, geometry="geometry", crs=CRS_AREA)


def make_hazard_raster(
    path: str | Path, *, extent_m: float = 20_000.0, res_m: float = 1000.0
) -> Path:
    """Synthetic PGA-like raster (g) in EPSG:3035 with a west-east gradient."""
    import rasterio
    from rasterio.transform import from_origin

    path = Path(path)
    n = int(extent_m / res_m)
    cols = np.linspace(0.05, 0.25, n, dtype="float32")
    data = np.tile(cols, (n, 1))
    transform = from_origin(ORIGIN[0], ORIGIN[1] + extent_m, res_m, res_m)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=n,
        width=n,
        count=1,
        dtype="float32",
        crs=CRS_AREA,
        transform=transform,
        nodata=-9999.0,
    ) as dst:
        dst.write(data, 1)
    return path
