import hashlib

import pytest

from eubucco_explorer.io import zenodo
from eubucco_explorer.io.zenodo import AmbiguousSelection, ChecksumError, ZenodoFile

NEW_API = {
    "files": [
        {
            "key": "v0.1-PRT.gpkg",
            "size": 10,
            "checksum": "md5:abc",
            "links": {"self": "https://z/api/files/1"},
        },
        {"key": "v0.1-ESP.gpkg", "size": 20, "links": {"self": "https://z/api/files/2"}},
        {"key": "README.md", "size": 1, "links": {"self": "https://z/api/files/3"}},
    ]
}
OLD_API = {
    "files": [
        {"filename": "portugal.parquet", "filesize": 5, "links": {"download": "https://z/d/1"}}
    ]
}


def test_parse_both_api_generations():
    new, old = zenodo.parse_record(NEW_API), zenodo.parse_record(OLD_API)
    assert [f.name for f in new] == ["v0.1-PRT.gpkg", "v0.1-ESP.gpkg", "README.md"]
    assert new[0].md5 == "abc" and new[1].md5 is None
    assert old[0].name == "portugal.parquet" and old[0].url == "https://z/d/1"


def test_list_files_uses_injected_client():
    seen = []
    files = zenodo.list_files("123", get_json=lambda url: seen.append(url) or NEW_API)
    assert seen == ["https://zenodo.org/api/records/123"] and len(files) == 3


def test_select_by_name_token():
    files = zenodo.parse_record(
        {
            "files": [
                {"key": "eubucco_portugal.gpkg", "links": {"self": "u1"}},
                {"key": "eubucco_spain.gpkg", "links": {"self": "u2"}},
            ]
        }
    )
    assert [f.name for f in zenodo.select_files(files, "pt")] == ["eubucco_portugal.gpkg"]


def test_select_rejects_unknown_country_code():
    with pytest.raises(AmbiguousSelection, match="unknown country"):
        zenodo.select_files(zenodo.parse_record(NEW_API), "ZZ")


def test_select_lists_available_files_when_nothing_matches():
    with pytest.raises(AmbiguousSelection) as exc:
        zenodo.select_files(zenodo.parse_record(NEW_API), "FR")
    assert "0 file(s)" in str(exc.value) and "v0.1-PRT.gpkg" in str(exc.value)


def test_select_refuses_to_pick_between_several_matches():
    files = zenodo.parse_record(NEW_API)
    with pytest.raises(AmbiguousSelection, match="2 file"):
        zenodo.select_files([*files, *files], "ES")


class FakeResponse:
    def __init__(self, status, chunks):
        self.status_code, self._chunks = status, chunks

    def raise_for_status(self):
        if self.status_code >= 400 and self.status_code != 416:
            raise RuntimeError(self.status_code)

    def iter_content(self, chunk_size=0):
        yield from self._chunks


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, **kwargs):
        self.calls.append(kwargs.get("headers", {}))
        return self.responses.pop(0)


def make_file(content: bytes, **kw):
    return ZenodoFile(
        "f.bin", len(content), "https://z/f", f"md5:{hashlib.md5(content).hexdigest()}", **kw
    )


def test_download_writes_atomically_and_verifies(tmp_path):
    data = b"hello world"
    out = zenodo.download(
        make_file(data), tmp_path, session=FakeSession(FakeResponse(200, [data[:4], data[4:]]))
    )
    assert out.read_bytes() == data and not (tmp_path / "f.bin.part").exists()


def test_download_resumes_with_range(tmp_path):
    data = b"0123456789"
    (tmp_path / "f.bin.part").write_bytes(data[:4])
    session = FakeSession(FakeResponse(206, [data[4:]]))
    out = zenodo.download(make_file(data), tmp_path, session=session)
    assert session.calls == [{"Range": "bytes=4-"}] and out.read_bytes() == data


def test_download_restarts_when_server_ignores_range(tmp_path):
    data = b"0123456789"
    (tmp_path / "f.bin.part").write_bytes(b"junk")
    out = zenodo.download(make_file(data), tmp_path, session=FakeSession(FakeResponse(200, [data])))
    assert out.read_bytes() == data


def test_checksum_mismatch_raises_and_removes_file(tmp_path):
    bad = ZenodoFile("f.bin", 3, "https://z/f", "md5:" + "0" * 32)
    with pytest.raises(ChecksumError):
        zenodo.download(bad, tmp_path, session=FakeSession(FakeResponse(200, [b"abc"])))
    assert not (tmp_path / "f.bin").exists()


def test_existing_valid_file_is_not_downloaded_again(tmp_path):
    data = b"abc"
    (tmp_path / "f.bin").write_bytes(data)
    assert zenodo.download(make_file(data), tmp_path, session=FakeSession()).read_bytes() == data
