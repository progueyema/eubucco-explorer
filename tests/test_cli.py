import json

import pytest
from typer.testing import CliRunner

from eubucco_explorer import synthetic
from eubucco_explorer.cli import app
from eubucco_explorer.io import zenodo

pytest.importorskip("rasterio")
runner = CliRunner()


@pytest.fixture(scope="module")
def sample_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("sample")
    result = runner.invoke(app, ["sample", "--out-dir", str(out), "--n", "3000"])
    assert result.exit_code == 0, result.output
    return out


def test_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0 and result.output.strip() == "0.1.0"


def test_sample_writes_both_datasets_and_a_raster(sample_dir):
    assert {p.name for p in sample_dir.iterdir()} == {
        "eubucco_like.parquet",
        "variant_like.parquet",
        "pga.tif",
    }


def test_convert_normalises_a_raw_gpkg(tmp_path):
    raw = synthetic.make_buildings(500)
    raw.to_file(tmp_path / "raw.gpkg", driver="GPKG")
    result = runner.invoke(
        app,
        ["convert", str(tmp_path / "raw.gpkg"), str(tmp_path / "out.parquet"), "--country", "XX"],
    )
    assert result.exit_code == 0, result.output
    assert "'height_m': 'height'" in result.output and (tmp_path / "out.parquet").exists()


def test_profile_json_and_report(sample_dir, tmp_path):
    result = runner.invoke(
        app,
        [
            "profile",
            str(sample_dir / "eubucco_like.parquet"),
            "--json",
            "--out",
            str(tmp_path / "rep"),
        ],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output[: result.output.index("report written")])
    assert payload["summary"]["n_buildings"] == 3000
    assert (tmp_path / "rep" / "report.md").exists() and (
        tmp_path / "rep" / "completeness.png"
    ).exists()


def test_compare_prints_json(sample_dir):
    result = runner.invoke(
        app,
        [
            "compare",
            str(sample_dir / "eubucco_like.parquet"),
            str(sample_dir / "variant_like.parquet"),
        ],
    )
    assert result.exit_code == 0, result.output
    assert 0 < json.loads(result.output)["coverage_a_by_b"] < 1


def test_exposure_writes_csv(sample_dir, tmp_path):
    out = tmp_path / "exposure.csv"
    result = runner.invoke(
        app,
        [
            "exposure",
            str(sample_dir / "eubucco_like.parquet"),
            str(sample_dir / "pga.tif"),
            "--out",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    assert (
        out.read_text().splitlines()[0]
        == "hazard_class,age_band,height_band,n_buildings,footprint_km2"
    )


def test_fetch_list_uses_zenodo_listing(monkeypatch):
    files = [zenodo.ZenodoFile("a.gpkg", 2_000_000, "u")]
    monkeypatch.setattr(zenodo, "list_files", lambda *a, **k: files)
    result = runner.invoke(app, ["fetch", "--list"])
    assert result.exit_code == 0 and "a.gpkg" in result.output


def test_profile_accepts_density_thresholds(sample_dir):
    result = runner.invoke(
        app,
        [
            "profile",
            str(sample_dir / "eubucco_like.parquet"),
            "--density-thresholds",
            "20,200",
            "--cell-m",
            "500",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "20 and 200 buildings per km2" in result.output


def test_inspect_script_shows_provenance_and_default_values(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    import geopandas as gpd
    from shapely import box

    g = gpd.GeoDataFrame(
        {
            "id": list("abcd"),
            "type": ["residential"] * 3 + ["non-residential"],
            "height": [5.0, 5.0, 5.0, 12.0],
            "height_source": ["ml", "ml", "ml", "osm"],
            "construction_year": [None, None, None, 1990.0],
        },
        geometry=[box(i, 0, i + 1, 1) for i in range(4)],
        crs="EPSG:3035",
    )
    g.to_file(tmp_path / "raw.gpkg", driver="GPKG")
    script = Path(__file__).resolve().parents[1] / "scripts" / "inspect_raw.py"
    out = subprocess.run(
        [sys.executable, str(script), str(tmp_path / "raw.gpkg")],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert (
        "Values of 'height_source'" in out and "Most frequent values of 'height': 5 (75.0%)" in out
    )
