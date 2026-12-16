import geopandas as gpd
import pandas as pd
import pytest
import shapely
from shapely import box

from eubucco_explorer.sources import overture


def test_query_contains_release_and_bbox():
    sql = overture.build_query("2025-10-22.0", (-9.5, 36.9, -6.2, 42.2), limit=100)
    assert "release/2025-10-22.0/theme=buildings/type=building" in sql
    assert (
        "bbox.xmin <= -6.2" in sql and "bbox.ymax >= 42.2" not in sql and "bbox.ymin <= 42.2" in sql
    )
    assert sql.endswith("LIMIT 100")


@pytest.mark.parametrize("release", ["latest", "2025-10-22", "2025-10-22.0'; DROP TABLE x;--"])
def test_bad_release_names_are_rejected(release):
    with pytest.raises(ValueError, match="release"):
        overture.build_query(release, (0, 0, 1, 1))


def test_bad_bbox_is_rejected():
    with pytest.raises(ValueError, match="bbox"):
        overture.build_query("2025-10-22.0", (1, 0, 0, 1))


def test_wkb_decoding_and_normalisation():
    df = pd.DataFrame(
        {
            "id": ["a", "b"],
            "height": [12.5, None],
            "class": ["house", "commercial"],
            "geometry": [box(0, 0, 1, 1).wkb, box(2, 2, 3, 3).wkb],
        }
    )
    raw = overture.to_geodataframe(df)
    assert isinstance(raw, gpd.GeoDataFrame) and raw.crs.to_epsg() == 4326
    out = overture.normalize_overture(raw)
    assert out["building_type"].astype(str).tolist() == ["residential", "non_residential"]
    assert out["height_m"].iloc[0] == 12.5 and out["source"].iloc[0] == "overture"
    assert shapely.is_valid(out.geometry.values).all()
