import sys
import types

import pytest
import requests
from typer.testing import CliRunner

from eubucco_explorer.cli import app
from eubucco_explorer.io import zenodo

runner = CliRunner()


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (requests.exceptions.SSLError("CERTIFICATE_VERIFY_FAILED"), "--system-certs"),
        (requests.exceptions.ProxyError("407"), "HTTPS_PROXY"),
        (requests.exceptions.ConnectTimeout("slow"), "timed out"),
        (requests.exceptions.ConnectionError("down"), "Could not reach"),
        (requests.exceptions.RequestException("odd"), "Network error"),
    ],
)
def test_errors_are_explained_with_a_remedy(exc, expected):
    assert expected in zenodo.explain_network_error(exc)


def test_ssl_message_never_suggests_disabling_verification():
    msg = zenodo.explain_network_error(requests.exceptions.SSLError("x"))
    assert "REQUESTS_CA_BUNDLE" in msg and "Do not disable" in msg


def test_fetch_reports_ssl_errors_without_a_traceback(monkeypatch):
    def boom(*a, **k):
        raise requests.exceptions.SSLError(
            "certificate verify failed: unable to get local issuer certificate"
        )

    monkeypatch.setattr(zenodo, "list_files", boom)
    result = runner.invoke(app, ["fetch", "--list"])
    assert result.exit_code == 1
    assert "--system-certs" in result.output and "Traceback" not in result.output


def test_system_certs_flag_injects_the_os_trust_store(monkeypatch):
    calls = []
    fake = types.SimpleNamespace(inject_into_ssl=lambda: calls.append("injected"))
    monkeypatch.setitem(sys.modules, "truststore", fake)
    monkeypatch.setattr(zenodo, "list_files", lambda *a, **k: [])
    result = runner.invoke(app, ["fetch", "--list", "--system-certs"])
    assert result.exit_code == 0 and calls == ["injected"]


def test_env_variable_also_enables_system_certs(monkeypatch):
    calls = []
    monkeypatch.setitem(
        sys.modules, "truststore", types.SimpleNamespace(inject_into_ssl=lambda: calls.append(1))
    )
    monkeypatch.setattr(zenodo, "list_files", lambda *a, **k: [])
    result = runner.invoke(app, ["fetch", "--list"], env={"EUBUCCO_SYSTEM_CERTS": "1"})
    assert result.exit_code == 0 and calls == [1]


def test_missing_truststore_gives_a_clear_message(monkeypatch):
    monkeypatch.setitem(
        sys.modules, "truststore", None
    )  # makes `import truststore` raise ImportError
    assert zenodo.enable_system_certificates() is False
    result = runner.invoke(app, ["fetch", "--list", "--system-certs"])
    assert result.exit_code == 1 and "pip install truststore" in result.output
