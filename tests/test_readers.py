import geopandas as gpd
import pytest

from eubucco_explorer.io.readers import read_any, read_geoparquet, read_vector, write_geoparquet


def test_geoparquet_roundtrip_keeps_crs_and_columns(canon, tmp_path):
    path = write_geoparquet(canon, tmp_path / "x.parquet")
    back = read_geoparquet(path)
    assert (
        back.crs == canon.crs
        and list(back.columns) == list(canon.columns)
        and len(back) == len(canon)
    )
    assert str(back["construction_year"].dtype) == "Int16"


def test_geoparquet_bbox_and_columns(canon, tmp_path):
    path = write_geoparquet(canon, tmp_path / "x.parquet")
    xmin, ymin, xmax, ymax = canon.total_bounds
    half = (xmin, ymin, (xmin + xmax) / 2, ymax)
    part = read_geoparquet(path, bbox=half)
    assert 0 < len(part) < len(canon)
    assert (
        part.geometry.bounds.minx <= half[2]
    ).all()  # every returned building starts inside the box
    assert list(read_geoparquet(path, columns=["height_m", "geometry"]).columns) == [
        "height_m",
        "geometry",
    ]


def test_vector_bbox_pushdown(canon, tmp_path):
    path = tmp_path / "x.gpkg"
    canon.to_file(path, driver="GPKG")
    xmin, ymin, xmax, ymax = canon.total_bounds
    part = read_vector(path, bbox=(xmin, ymin, (xmin + xmax) / 2, ymax))
    assert 0 < len(part) < len(canon)


def test_read_any_dispatch_and_error(canon, tmp_path):
    write_geoparquet(canon, tmp_path / "a.parquet")
    canon.to_file(tmp_path / "b.gpkg", driver="GPKG")
    assert len(read_any(tmp_path / "a.parquet")) == len(read_any(tmp_path / "b.gpkg")) == len(canon)
    with pytest.raises(ValueError, match="unsupported"):
        read_any(tmp_path / "c.csv")
    assert isinstance(read_any(tmp_path / "a.parquet"), gpd.GeoDataFrame)
