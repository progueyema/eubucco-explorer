import pytest

from eubucco_explorer.io.duck import attribute_completeness
from eubucco_explorer.io.readers import write_geoparquet


def test_duckdb_completeness_matches_pandas(canon, tmp_path):
    path = write_geoparquet(canon, tmp_path / "x.parquet")
    res = attribute_completeness(path)
    assert res["n_buildings"] == len(canon)
    assert res["height_m"] == pytest.approx(canon["height_m"].notna().mean())
    assert res["construction_year"] == pytest.approx(canon["construction_year"].notna().mean())
    assert res["building_type"] == pytest.approx(
        (canon["building_type"].astype(str) != "unknown").mean()
    )


def test_path_with_quote_is_escaped(canon, tmp_path):
    path = write_geoparquet(canon.head(10), tmp_path / "it's.parquet")
    assert attribute_completeness(path)["n_buildings"] == 10
