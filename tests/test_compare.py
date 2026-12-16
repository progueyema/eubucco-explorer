import geopandas as gpd
import numpy as np
import pytest
import shapely
from shapely import box

from eubucco_explorer.metrics.compare import compare, covered_fraction
from eubucco_explorer.schema import normalize


def canon(boxes):
    g = gpd.GeoDataFrame(
        {"id": [str(i) for i in range(len(boxes))]}, geometry=boxes, crs="EPSG:3035"
    )
    return normalize(g, source="s")


def test_identical_datasets_cover_each_other_fully():
    a = canon([box(0, 0, 10, 10), box(50, 50, 60, 60)])
    res = compare(a, a)
    assert res.coverage_a_by_b == pytest.approx(1.0, abs=1e-6) and res.matched_share_a == 1.0


def test_disjoint_datasets_have_no_overlap():
    res = compare(canon([box(0, 0, 10, 10)]), canon([box(1000, 1000, 1010, 1010)]))
    assert res.coverage_a_by_b == 0.0 and res.matched_share_a == 0.0


def test_half_overlap_is_measured_exactly():
    a, b = canon([box(0, 0, 10, 10)]), canon([box(5, 0, 15, 10)])
    res = compare(a, b)
    assert res.coverage_a_by_b == pytest.approx(0.5, abs=1e-6)
    assert res.matched_share_a == 1.0  # exactly at the 0.5 threshold


def test_overlapping_polygons_of_b_are_not_double_counted():
    a = np.array([box(0, 0, 10, 10)])
    b = np.array([box(0, 0, 10, 10), box(0, 0, 10, 10), box(2, 2, 8, 8)])
    assert covered_fraction(a, b)[0] == pytest.approx(1.0)


def test_empty_b_gives_zero():
    assert covered_fraction(np.array([box(0, 0, 1, 1)]), np.array([], dtype=object))[0] == 0.0


def test_areas_and_counts_reported():
    a, b = canon([box(0, 0, 10, 10)]), canon([box(0, 0, 10, 10), box(100, 0, 110, 10)])
    res = compare(a, b)
    assert (res.n_a, res.n_b) == (1, 2)
    assert res.area_a_km2 == pytest.approx(100 / 1e6, rel=1e-3) and res.area_b_km2 == pytest.approx(
        200 / 1e6, rel=1e-3
    )
    assert res.coverage_b_by_a == pytest.approx(0.5, abs=1e-3)


def test_synthetic_pair_has_partial_overlap_better_in_dense_areas(canon, variant):
    res = compare(canon, variant)
    assert 0.3 < res.coverage_a_by_b < 0.95
    cov = res.by_density["mean_coverage"]
    assert cov["urban"] > cov["rural"]


def test_invalid_geometries_do_not_crash():
    bowtie = shapely.Polygon([(0, 0), (2, 2), (2, 0), (0, 2)])
    a = canon([bowtie, box(10, 10, 11, 11)])
    assert compare(a, a).n_a == 2
