import json

import geopandas as gpd
import pytest
from shapely import Polygon, box

from eubucco_explorer.metrics.profile import profile
from eubucco_explorer.schema import normalize


def test_profile_counts_and_completeness(canon):
    res = profile(canon)
    assert res.summary["n_buildings"] == len(canon)
    assert res.completeness.loc["all", "n_buildings"] == len(canon)
    assert res.completeness.loc["all", "height_m"] == pytest.approx(
        canon["height_m"].notna().mean()
    )
    assert res.completeness.drop(index="all")["n_buildings"].sum() == len(canon)


def test_synthetic_completeness_grows_with_density(canon):
    comp = profile(canon).completeness
    assert comp.loc["urban", "height_m"] > comp.loc["rural", "height_m"]
    assert comp.loc["urban", "construction_year"] > comp.loc["rural", "construction_year"]


def test_quality_flags_detect_duplicates_and_invalid_geometry():
    bowtie = Polygon([(0, 0), (2, 2), (2, 0), (0, 2)])
    g = gpd.GeoDataFrame(
        {"id": list("abcd")},
        geometry=[box(0, 0, 1, 1), box(0, 0, 1, 1), bowtie, box(5, 5, 6, 6)],
        crs="EPSG:3035",
    )
    res = profile(normalize(g, source="s"))
    assert res.geometry_qa["duplicate_geometry_share"] == pytest.approx(0.25)
    assert res.geometry_qa["invalid_share"] == pytest.approx(0.25)


def test_large_footprints_are_flagged():
    g = gpd.GeoDataFrame(
        {"id": ["a", "b"]}, geometry=[box(0, 0, 10, 10), box(100, 100, 300, 300)], crs="EPSG:3035"
    )
    assert profile(normalize(g, source="s")).geometry_qa["share_over_5000_m2"] == pytest.approx(0.5)


def test_outputs_are_serialisable_and_readable(canon):
    res = profile(canon)
    json.dumps(res.to_dict(), default=str)
    md = res.to_markdown("T")
    assert md.startswith("# T") and "Attribute completeness" in md


def test_empty_dataset_is_rejected(canon):
    with pytest.raises(ValueError, match="empty"):
        profile(canon.iloc[0:0])
