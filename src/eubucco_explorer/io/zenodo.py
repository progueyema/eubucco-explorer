"""Zenodo access with runtime file discovery, resumable downloads and checksum verification.

File names of the EUBUCCO record are deliberately NOT hard-coded: the file list is read from
the Zenodo API at run time, then filtered by country. If the selection is empty or ambiguous
the available names are listed, so a layout change never silently downloads the wrong file.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from ..constants import COUNTRIES, ISO3, ZENODO_API, ZENODO_RECORD_ID


class ZenodoError(RuntimeError):
    """Base error for Zenodo access problems."""


class AmbiguousSelection(ZenodoError):
    """The country filter matched zero or several files."""


def enable_system_certificates() -> bool:
    """Make Python trust the operating system certificate store.

    Needed behind corporate proxies that re-sign HTTPS traffic with a company root certificate:
    that certificate is in the Windows store, but not in the bundle shipped with ``requests``.
    Returns False when the optional ``truststore`` package is not installed.
    """
    try:
        import truststore
    except ImportError:
        return False
    truststore.inject_into_ssl()
    return True


def explain_network_error(exc: Exception) -> str:
    """Human-readable explanation, with remedies, of a failed request."""
    detail = " ".join(str(exc).split())[:240]
    if isinstance(exc, requests.exceptions.SSLError):
        return (
            "TLS certificate verification failed. This usually means that a corporate "
            "proxy re-signs HTTPS traffic with a certificate Python does not know.\n"
            "Remedies, safest first:\n"
            "  1. pip install truststore, then rerun with --system-certs\n"
            "     (or set EUBUCCO_SYSTEM_CERTS=1) to use the OS certificate store;\n"
            "  2. export the proxy root certificate as PEM and set REQUESTS_CA_BUNDLE\n"
            "     to its path;\n"
            "  3. ask your IT team. Do not disable certificate verification.\n"
            f"Details: {detail}"
        )
    if isinstance(exc, requests.exceptions.ProxyError):
        return (
            "Proxy error. Check the HTTPS_PROXY / HTTP_PROXY variables and your "
            f"credentials.\nDetails: {detail}"
        )
    if isinstance(exc, requests.exceptions.Timeout):
        return f"The request timed out. Check the network or retry later.\nDetails: {detail}"
    if isinstance(exc, requests.exceptions.ConnectionError):
        return (
            "Could not reach the server. Check the network, a VPN or proxy "
            f"settings.\nDetails: {detail}"
        )
    return f"Network error: {detail}"


class DownloadTooLarge(ZenodoError):
    """The file exceeds the allowed download size (guards against accidental huge downloads)."""


class ChecksumError(ZenodoError):
    """A downloaded file does not match the checksum announced by Zenodo."""


@dataclass(frozen=True)
class ZenodoFile:
    name: str
    size: int
    url: str
    checksum: str | None = None  # "md5:<hex>" as announced by Zenodo, when available

    @property
    def md5(self) -> str | None:
        if self.checksum and self.checksum.lower().startswith("md5:"):
            return self.checksum.split(":", 1)[1].lower()
        return None


def _http_get_json(url: str, timeout: float = 30.0) -> dict[str, Any]:
    response = requests.get(url, timeout=timeout, headers={"Accept": "application/json"})
    response.raise_for_status()
    return response.json()


def parse_record(record: dict[str, Any]) -> list[ZenodoFile]:
    """Parse the ``files`` section of a Zenodo record (both API generations are handled)."""
    files = []
    for item in record.get("files", []):
        name = item.get("key") or item.get("filename")
        links = item.get("links", {})
        url = links.get("self") or links.get("download")
        if not name or not url:
            continue
        files.append(
            ZenodoFile(
                name=name,
                size=int(item.get("size") or item.get("filesize") or 0),
                url=url,
                checksum=item.get("checksum"),
            )
        )
    return files


def list_files(
    record_id: str = ZENODO_RECORD_ID, get_json: Callable[[str], dict[str, Any]] = _http_get_json
) -> list[ZenodoFile]:
    return parse_record(get_json(ZENODO_API.format(record_id=record_id)))


def select_files(
    files: list[ZenodoFile],
    country: str,
    extensions: tuple[str, ...] = (".gpkg", ".parquet", ".geoparquet"),
) -> list[ZenodoFile]:
    """Select a country's file by ISO-2/ISO-3 code or English name found in the file name."""
    iso = country.strip().upper()
    if iso not in COUNTRIES:
        raise AmbiguousSelection(f"unknown country code {country!r}; known: {sorted(COUNTRIES)}")
    wanted = {iso.lower(), ISO3[iso].lower(), COUNTRIES[iso]}
    selected = []
    for f in files:
        if not f.name.lower().endswith(extensions):
            continue
        tokens = set(re.split(r"[^a-z0-9]+", f.name.lower()))
        if wanted & tokens:
            selected.append(f)
    if len(selected) != 1:
        names = [f.name for f in files]
        raise AmbiguousSelection(
            f"{len(selected)} file(s) match {country!r} among {len(files)} available: {names}"
        )
    return selected


def format_size(n_bytes: int) -> str:
    """Compact size, in GB from 1 GB upwards, in MB below."""
    return f"{n_bytes / 1e9:.1f} GB" if n_bytes >= 1e9 else f"{n_bytes / 1e6:.1f} MB"


def select_by_name(files: list[ZenodoFile], name: str) -> ZenodoFile:
    """Exact file name; lists the available names when it is not found."""
    for f in files:
        if f.name == name:
            return f
    raise AmbiguousSelection(f"no file named {name!r}; available: {[f.name for f in files]}")


def ensure_size_allowed(file: ZenodoFile, max_gb: float) -> None:
    if file.size > max_gb * 1e9:
        raise DownloadTooLarge(
            f"{file.name} is {format_size(file.size)}, above the limit of {max_gb:g} GB. "
            "Refusing to download. Raise the limit with --max-gb if this is intended."
        )


def md5sum(path: Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.md5()  # noqa: S324 - integrity check against the checksum announced by Zenodo
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify(path: Path, file: ZenodoFile) -> bool:
    return file.md5 is None or md5sum(path) == file.md5


def download(
    file: ZenodoFile,
    dest_dir: Path,
    *,
    session: Any = None,
    chunk_size: int = 1 << 20,
    verify: bool = True,
) -> Path:
    """Download with HTTP Range resume; write to ``.part`` then rename atomically."""
    session = session or requests.Session()
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / file.name
    part = dest.with_name(dest.name + ".part")
    if dest.exists() and (not verify or _verify(dest, file)):
        return dest

    start = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={start}-"} if start else {}
    response = session.get(file.url, stream=True, headers=headers, timeout=60)
    if response.status_code == 416 and start:  # nothing left to fetch: part is already complete
        part.replace(dest)
    else:
        response.raise_for_status()
        resumed = start > 0 and response.status_code == 206
        with part.open("ab" if resumed else "wb") as fh:
            for chunk in response.iter_content(chunk_size=chunk_size):
                if chunk:
                    fh.write(chunk)
        part.replace(dest)
    if verify and not _verify(dest, file):
        dest.unlink(missing_ok=True)
        raise ChecksumError(f"checksum mismatch for {file.name}: expected {file.md5}")
    return dest
