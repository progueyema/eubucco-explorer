import pytest
from typer.testing import CliRunner

from eubucco_explorer.cli import app
from eubucco_explorer.io import zenodo
from eubucco_explorer.io.zenodo import AmbiguousSelection, DownloadTooLarge, ZenodoFile

runner = CliRunner()

# Layout actually observed on the EUBUCCO v0.1 record: one huge archive and a 24-byte link file.
REAL_LAYOUT = [
    ZenodoFile(
        "eubucco-v0_1.zip", 103_259_200_000, "https://z/zip", "md5:de28be801e5ac67d864b2001d890d03d"
    ),
    ZenodoFile("link_to_data.txt", 24, "https://z/txt", "md5:8a476d698b4e37f661ebcd36e9c078c0"),
]


@pytest.fixture
def real_layout(monkeypatch):
    monkeypatch.setattr(zenodo, "list_files", lambda *a, **k: REAL_LAYOUT)


def test_format_size_switches_unit():
    assert zenodo.format_size(24) == "0.0 MB"
    assert zenodo.format_size(103_259_200_000) == "103.3 GB"


def test_size_guard_blocks_the_all_countries_archive():
    with pytest.raises(DownloadTooLarge, match="103.3 GB"):
        zenodo.ensure_size_allowed(REAL_LAYOUT[0], 5.0)
    zenodo.ensure_size_allowed(REAL_LAYOUT[1], 5.0)  # the 24-byte file is fine
    zenodo.ensure_size_allowed(REAL_LAYOUT[0], 200.0)  # an explicit higher limit is honoured


def test_select_by_name_is_exact():
    assert zenodo.select_by_name(REAL_LAYOUT, "link_to_data.txt") is REAL_LAYOUT[1]
    with pytest.raises(AmbiguousSelection, match="eubucco-v0_1.zip"):
        zenodo.select_by_name(REAL_LAYOUT, "link_to_data")


def test_list_shows_sizes_in_gb(real_layout):
    result = runner.invoke(app, ["fetch", "--list"])
    assert result.exit_code == 0
    assert "103.3 GB  eubucco-v0_1.zip" in result.output and "link_to_data.txt" in result.output


def test_fetch_country_explains_where_country_files_are(real_layout):
    result = runner.invoke(app, ["fetch", "PT"])
    assert result.exit_code == 1
    assert "eubucco.com/data" in result.output and "Traceback" not in result.output


def test_fetch_refuses_the_huge_archive_by_name(real_layout):
    result = runner.invoke(app, ["fetch", "--file", "eubucco-v0_1.zip"])
    assert result.exit_code == 1 and "Refusing to download" in result.output


def test_fetch_small_file_by_name(real_layout, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(
        zenodo, "download", lambda f, dest, **k: calls.append((f.name, dest)) or dest / f.name
    )
    result = runner.invoke(app, ["fetch", "--file", "link_to_data.txt", "--dest", str(tmp_path)])
    assert result.exit_code == 0 and calls == [("link_to_data.txt", tmp_path)]
