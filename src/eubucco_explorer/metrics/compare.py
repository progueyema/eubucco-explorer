"""Pairwise comparison of two building datasets, following the JRC approach.

Step 1: counts and total footprint areas. Step 2: geometric intersection, expressed as the share
of dataset A's area that is covered by dataset B (and the reverse). Overlapping polygons of B are
dissolved per building of A first, so that no area is counted twice.
"""

from __future__ import annotations

from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from ..constants import CRS_AREA
from .density import density_classes

MATCH_EPS = (
    1e-9  # numeric tolerance: a building covered exactly at the threshold must count as matched
)


@dataclass
class ComparisonResult:
    n_a: int
    n_b: int
    area_a_km2: float
    area_b_km2: float
    coverage_a_by_b: float  # share of A's footprint area covered by B
    coverage_b_by_a: float
    matched_share_a: (
        float  # share of A buildings with at least `match_threshold` of their area covered by B
    )
    matched_share_b: float
    by_density: pd.DataFrame

    def to_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "by_density"}
        d["by_density"] = self.by_density.round(4).reset_index().to_dict(orient="records")
        return d


def _prepare(gdf: gpd.GeoDataFrame) -> np.ndarray:
    geoms = gdf.geometry.to_crs(CRS_AREA) if gdf.crs != CRS_AREA else gdf.geometry
    return shapely.make_valid(geoms.values)


def covered_fraction(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """For each geometry of ``a``, the fraction of its area covered by the union of ``b``."""
    area = shapely.area(a)
    covered = np.zeros(len(a))
    if len(b) == 0:
        return covered
    tree = shapely.STRtree(b)
    ia, ib = tree.query(a, predicate="intersects")
    if len(ia):
        pairs = pd.DataFrame({"ia": ia, "ib": ib})
        for i, group in pairs.groupby("ia", sort=False):
            union = shapely.union_all(b[group["ib"].to_numpy()])
            covered[i] = shapely.area(shapely.intersection(a[i], union))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(area > 0, covered / area, 0.0)


def compare(
    a: gpd.GeoDataFrame, b: gpd.GeoDataFrame, *, match_threshold: float = 0.5
) -> ComparisonResult:
    """Compare two canonical datasets over the same area (clip both to the same extent first)."""
    ga, gb = _prepare(a), _prepare(b)
    area_a, area_b = shapely.area(ga), shapely.area(gb)
    frac_a, frac_b = covered_fraction(ga, gb), covered_fraction(gb, ga)
    dens = density_classes(a)
    by_density = (
        pd.DataFrame(
            {
                "density_class": dens.to_numpy(),
                "frac": frac_a,
                "matched": frac_a >= match_threshold - MATCH_EPS,
            }
        )
        .groupby("density_class", observed=True)
        .agg(
            n_a=("frac", "size"), mean_coverage=("frac", "mean"), matched_share=("matched", "mean")
        )
    )
    return ComparisonResult(
        n_a=len(ga),
        n_b=len(gb),
        area_a_km2=float(area_a.sum() / 1e6),
        area_b_km2=float(area_b.sum() / 1e6),
        coverage_a_by_b=float((frac_a * area_a).sum() / area_a.sum()),
        coverage_b_by_a=float((frac_b * area_b).sum() / area_b.sum()),
        matched_share_a=float((frac_a >= match_threshold - MATCH_EPS).mean()),
        matched_share_b=float((frac_b >= match_threshold - MATCH_EPS).mean()),
        by_density=by_density,
    )
