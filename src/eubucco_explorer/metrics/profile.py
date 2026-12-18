"""Profile of one building dataset: size, attribute completeness and geometry quality flags."""

from __future__ import annotations

from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from ..constants import CRS_AREA, DENSITY_THRESHOLDS
from .density import building_density, density_classes

LARGE_FOOTPRINT_M2 = 5_000.0  # illustrative: very large footprints can reveal merged buildings


@dataclass
class ProfileResult:
    summary: dict
    completeness: pd.DataFrame
    geometry_qa: dict
    area_quantiles: pd.Series

    def to_dict(self) -> dict:
        return {
            "summary": self.summary,
            "completeness": self.completeness.round(4).reset_index().to_dict(orient="records"),
            "geometry_qa": self.geometry_qa,
            "area_quantiles_m2": self.area_quantiles.round(1).to_dict(),
        }

    def to_markdown(self, title: str = "Dataset profile") -> str:
        lines = [f"# {title}", "", "## Summary", ""]
        lines += [f"- **{k}**: {v}" for k, v in self.summary.items()]
        lines += [
            "",
            "## Attribute completeness by density class",
            "",
            self.completeness.assign(
                **{
                    c: self.completeness[c].map("{:.1%}".format)
                    for c in self.completeness.columns
                    if c != "n_buildings"
                }
            ).to_markdown()
            if _has_tabulate()
            else self.completeness.round(3).to_string(),
            "",
            "## Geometry quality flags",
            "",
        ]
        lines += [f"- **{k}**: {v}" for k, v in self.geometry_qa.items()]
        lines += [
            "",
            "## Footprint area quantiles (m2)",
            "",
            *[f"- p{q * 100:g}: {v:,.1f}" for q, v in self.area_quantiles.items()],
        ]
        return "\n".join(lines) + "\n"


def _has_tabulate() -> bool:
    try:
        import tabulate  # noqa: F401
    except ImportError:
        return False
    return True


def _completeness(gdf: gpd.GeoDataFrame) -> pd.DataFrame:
    known = pd.DataFrame(
        {
            "height_m": gdf["height_m"].notna(),
            "construction_year": gdf["construction_year"].notna(),
            "building_type": gdf["building_type"].astype(str) != "unknown",
        }
    )
    by_class = known.groupby(gdf["density_class"], observed=True).mean()
    by_class.insert(0, "n_buildings", gdf.groupby("density_class", observed=True).size())
    total = known.mean().to_frame().T
    total.insert(0, "n_buildings", len(gdf))
    total.index = ["all"]
    return pd.concat([by_class, total])


def profile(
    gdf: gpd.GeoDataFrame,
    *,
    thresholds: tuple[float, float] = DENSITY_THRESHOLDS,
    cell_m: float = 1000.0,
) -> ProfileResult:
    """Profile a canonical GeoDataFrame (see ``schema.normalize``)."""
    if gdf.empty:
        raise ValueError("cannot profile an empty dataset")
    gdf = gdf.copy()
    gdf["density_class"] = density_classes(
        gdf, cell_m=cell_m, thresholds=thresholds
    )
    dens = building_density(gdf, cell_m=cell_m)
    geom = gdf.geometry.to_crs(CRS_AREA)
    area = geom.area
    valid = shapely.is_valid(geom.values)
    wkb = geom.to_wkb()
    vertices = shapely.get_num_coordinates(geom.values)
    summary = {
        "n_buildings": int(len(gdf)),
        "footprint_area_km2": round(float(area.sum()) / 1e6, 3),
        "sources": ", ".join(sorted(gdf["source"].unique())),
        "density_per_km2 (p50 / p90 / max)": (
            f"{dens.quantile(0.5):,.0f} / {dens.quantile(0.9):,.0f} / {dens.max():,.0f}"
        ),
        "density_thresholds": f"{thresholds[0]:g} and {thresholds[1]:g} buildings per km2",
        "countries": ", ".join(sorted(c for c in gdf["country"].unique() if c)) or "n/a",
    }
    geometry_qa = {
        "invalid_share": round(float((~valid).mean()), 4),
        "duplicate_geometry_share": round(float(wkb.duplicated().mean()), 4),
        "median_vertices": float(np.median(vertices)),
        f"share_over_{int(LARGE_FOOTPRINT_M2)}_m2": round(
            float((area > LARGE_FOOTPRINT_M2).mean()), 4
        ),
    }
    quantiles = area.quantile([0.5, 0.9, 0.99, 0.999]).rename("area_m2")
    return ProfileResult(summary, _completeness(gdf), geometry_qa, quantiles)
