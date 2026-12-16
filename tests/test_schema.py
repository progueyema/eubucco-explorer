import geopandas as gpd
import pandas as pd
import pytest
from shapely import box

from eubucco_explorer.schema import (
    BUILDING_TYPES,
    CANONICAL_COLUMNS,
    SchemaError,
    normalize,
    resolve_columns,
)


def make(**cols):
    n = len(next(iter(cols.values())))
    return gpd.GeoDataFrame(cols, geometry=[box(i, 0, i + 1, 1) for i in range(n)], crs="EPSG:3035")


def test_resolve_is_case_insensitive_and_unique():
    m = resolve_columns(["ID", "Height", "AGE", "Type"])
    assert m == {
        "building_id": "ID",
        "height_m": "Height",
        "construction_year": "AGE",
        "building_type": "Type",
    }


def test_resolve_reports_missing_attributes():
    assert resolve_columns(["id"])["height_m"] is None


def test_normalize_schema_crs_and_dtypes(raw):
    out = normalize(raw, source="s", country="PT")
    assert list(out.columns) == CANONICAL_COLUMNS
    assert out.crs.to_epsg() == 4326
    assert str(out["height_m"].dtype) == "float32"
    assert str(out["construction_year"].dtype) == "Int16"
    assert set(out["building_type"].cat.categories) == set(BUILDING_TYPES)
    assert (out["country"] == "PT").all() and (out["source"] == "s").all()
    assert out.attrs["column_mapping"]["height_m"] == "height"


def test_implausible_values_become_missing():
    g = make(
        id=["a", "b", "c", "d"],
        height=[10, -3, 0, 5000],
        age=[1900, 1200, 3000, 2001],
        type=["house"] * 4,
    )
    out = normalize(g, source="s")
    assert out["height_m"].notna().tolist() == [True, False, False, False]
    assert out["construction_year"].notna().tolist() == [True, True, False, True]


def test_type_mapping_defaults_to_unknown():
    out = normalize(make(type=["House", "COMMERCIAL", "weird", None]), source="s")
    assert out["building_type"].astype(str).tolist() == [
        "residential",
        "non_residential",
        "unknown",
        "unknown",
    ]


def test_missing_attribute_columns_do_not_fail():
    out = normalize(make(id=["a", "b"]), source="s")
    assert out["height_m"].isna().all() and out["construction_year"].isna().all()
    assert (out["building_type"].astype(str) == "unknown").all()


def test_ids_generated_when_absent():
    out = normalize(make(height=[3, 4]), source="src")
    assert out["building_id"].tolist() == ["src-0", "src-1"]


def test_no_crs_is_never_guessed():
    g = make(id=["a"]).set_crs(None, allow_override=True)
    with pytest.raises(SchemaError, match="CRS"):
        normalize(g, source="s")
    assert normalize(g, source="s", assume_crs="EPSG:3035").crs.to_epsg() == 4326


def test_non_polygon_input_raises():
    g = gpd.GeoDataFrame({"id": [1]}, geometry=gpd.points_from_xy([0], [0]), crs="EPSG:4326")
    with pytest.raises(SchemaError, match="polygon"):
        normalize(g, source="s")


def test_mapping_override_is_used():
    out = normalize(make(h_custom=[7, 8]), source="s", mapping={"height_m": "h_custom"})
    assert out["height_m"].tolist() == [7.0, 8.0]
    assert isinstance(out["height_m"], pd.Series)
