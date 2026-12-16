import geopandas as gpd
import numpy as np
from shapely import box

from eubucco_explorer.constants import CRS_AREA
from eubucco_explorer.metrics.density import density_classes


def grid(n_dense, n_sparse):
    dense = [
        box(
            4_300_000 + (i % 40) * 20,
            3_000_000 + (i // 40) * 20,
            4_300_000 + (i % 40) * 20 + 10,
            3_000_000 + (i // 40) * 20 + 10,
        )
        for i in range(n_dense)
    ]
    sparse = [
        box(4_320_000 + i * 5_000, 3_020_000, 4_320_000 + i * 5_000 + 10, 3_020_010)
        for i in range(n_sparse)
    ]
    return gpd.GeoDataFrame(geometry=dense + sparse, crs=CRS_AREA)


def test_classes_follow_cell_density():
    cls = density_classes(grid(1200, 5))
    assert (cls.iloc[:1200] == "urban").all()
    assert (cls.iloc[1200:] == "rural").all()


def test_intermediate_density_is_suburban():
    cls = density_classes(grid(300, 0))
    assert (cls == "suburban").all()


def test_index_and_crs_independence():
    g = grid(1200, 5)
    g.index = np.arange(len(g)) + 100
    a = density_classes(g)
    b = density_classes(g.to_crs("EPSG:4326"))
    assert a.index.equals(g.index) and (a.astype(str) == b.astype(str)).mean() > 0.99
