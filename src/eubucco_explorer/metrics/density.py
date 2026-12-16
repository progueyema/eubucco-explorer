"""Degree-of-urbanisation proxy from building density.

The JRC analyses coverage by degree of urbanisation. Here a simple, self-contained proxy is used
instead: the number of building centroids per 1 km cell of the EPSG:3035 grid. It is an
illustrative proxy (see docs/methodology.md); replacing it by the GHSL Degree of Urbanisation is on
the roadmap.
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from ..constants import CRS_AREA, DENSITY_LABELS, DENSITY_THRESHOLDS


def density_classes(
    gdf: gpd.GeoDataFrame,
    *,
    cell_m: float = 1000.0,
    thresholds: tuple[float, float] = DENSITY_THRESHOLDS,
    labels: tuple[str, str, str] = DENSITY_LABELS,
) -> pd.Series:
    """Class of each building from the density (buildings per km2) of its grid cell."""
    geom = gdf.geometry if gdf.crs == CRS_AREA else gdf.geometry.to_crs(CRS_AREA)
    c = geom.centroid
    cells = pd.DataFrame(
        {
            "ix": np.floor(c.x.to_numpy() / cell_m).astype(np.int64),
            "iy": np.floor(c.y.to_numpy() / cell_m).astype(np.int64),
        }
    )
    counts = cells.groupby(["ix", "iy"]).transform("size").to_numpy().ravel()
    density = counts / (cell_m / 1000.0) ** 2
    cls = pd.cut(
        density,
        bins=[-np.inf, thresholds[0], thresholds[1], np.inf],
        labels=list(labels),
        right=False,
    )
    return pd.Series(cls, index=gdf.index, name="density_class")
