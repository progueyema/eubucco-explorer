import geopandas as gpd
import numpy as np
import pytest
from shapely import box

from eubucco_explorer.constants import CRS_AREA
from eubucco_explorer.exposure.hazard import exposure_table, sample_raster
from eubucco_explorer.schema import normalize
from eubucco_explorer.synthetic import ORIGIN, make_hazard_raster

pytest.importorskip("rasterio")


@pytest.fixture
def raster(tmp_path):
    return make_hazard_raster(tmp_path / "pga.tif")


def test_sampling_follows_the_west_east_gradient(raster):
    x0, y0 = ORIGIN
    g = gpd.GeoDataFrame(
        geometry=[
            box(x0 + 500, y0 + 500, x0 + 510, y0 + 510),
            box(x0 + 19_500, y0 + 500, x0 + 19_510, y0 + 510),
        ],
        crs=CRS_AREA,
    )
    west, east = sample_raster(g, raster)
    assert west == pytest.approx(0.05, abs=1e-3) and east == pytest.approx(0.25, abs=1e-3)


def test_outside_the_raster_is_nan(raster):
    x0, y0 = ORIGIN
    g = gpd.GeoDataFrame(geometry=[box(x0 - 5000, y0, x0 - 4990, y0 + 10)], crs=CRS_AREA)
    assert np.isnan(sample_raster(g, raster).iloc[0])


def test_sampling_works_from_a_geographic_crs(canon, raster):
    values = sample_raster(canon, raster)
    assert len(values) == len(canon) and values.notna().mean() > 0.99
    assert values.between(0.05, 0.25).all()


def test_exposure_table_conserves_counts_and_area(canon, raster):
    table = exposure_table(canon, sample_raster(canon, raster), hazard_bins=[0, 0.1, 0.15, 0.2, 1])
    assert table["n_buildings"].sum() == len(canon)
    assert {"unknown"} <= set(table["age_band"]) and {"unknown"} <= set(table["height_band"])
    total_km2 = canon.geometry.to_crs(CRS_AREA).area.sum() / 1e6
    assert table["footprint_km2"].sum() == pytest.approx(total_km2)


def test_known_buildings_land_in_the_expected_bands():
    g = gpd.GeoDataFrame(
        {"id": ["a"], "height": [10.0], "age": [1960.0], "type": ["house"]},
        geometry=[box(0, 0, 10, 10)],
        crs=CRS_AREA,
    )
    c = normalize(g, source="s")
    import pandas as pd

    row = exposure_table(c, pd.Series([0.12], index=c.index), hazard_bins=[0, 0.1, 0.15, 1]).iloc[0]
    assert (
        "[1945, 1970)" in row["age_band"]
        and "[6, 12)" in row["height_band"]
        and "[0.1, 0.15)" in row["hazard_class"]
    )
