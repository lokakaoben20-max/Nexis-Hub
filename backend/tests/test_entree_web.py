"""Page `/entrer` où s'ouvre le lien des bots, et fichiers qui associent les
liens à l'app (`backend/app/entree_web.py`)."""

import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from messages import LANGUAGES, get_message

ROOT = Path(__file__).resolve().parents[2]
CERT = ":".join(["AB"] * 32)


@pytest.fixture
def client(monkeypatch, backend_db_url):
    monkeypatch.setenv("DATABASE_URL", backend_db_url)
    for name in ("NEXIS_ANDROID_CERT_SHA256", "APPLE_APP_ATTEST_APP_ID"):
        monkeypatch.delenv(name, raising=False)
    importlib.reload(importlib.import_module("backend.app.database"))
    importlib.reload(importlib.import_module("backend.app.models"))
    return TestClient(importlib.reload(importlib.import_module("backend.app.public")).app)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_page_speaks_the_language_of_the_link(client, lang):
    page = client.get(f"/entrer?l={lang}")
    assert page.status_code == 200 and f'<html lang="{lang}">' in page.text
    assert f">{get_message('entry_page_open', lang)}</a>" in page.text
    assert "$" not in page.text and "[Message manquant" not in page.text


def test_an_unknown_language_falls_back_to_french_and_nothing_is_echoed(client):
    page = client.get("/entrer", params={"l": '"><script>alert(1)</script>'})
    assert page.status_code == 200 and '<html lang="fr">' in page.text and "alert(1)" not in page.text


def test_the_page_allows_no_script_from_elsewhere_and_is_not_kept(client):
    headers = client.get("/entrer").headers
    policy = headers["content-security-policy"]
    assert "default-src 'none'" in policy and "script-src 'self'" in policy and "unsafe" not in policy
    assert headers["cache-control"] == "no-store" and headers["referrer-policy"] == "no-referrer"
    assert "noindex" in headers["x-robots-tag"]


def test_opening_the_page_needs_no_database():
    """Un aperçu de lien ne peut rien consommer : la page ne lit pas la base."""
    source = (ROOT / "backend/app/entree_web.py").read_text(encoding="utf-8")
    assert "SessionLocal" not in source and "import app_auth" not in source


@pytest.mark.parametrize("name", ["entree.css", "entree.js", "logo-clair.svg", "logo-sombre.svg", "Unbounded-600.woff2"])
def test_its_files_are_served(client, name):
    assert client.get(f"/entrer/{name}").status_code == 200


@pytest.mark.parametrize("name", ["entree.html", "..%2Fpublic.py", "autre.js"])
def test_no_other_file_is(client, name):
    assert client.get(f"/entrer/{name}").status_code == 404


def test_the_association_files_exist_only_once_configured(client, monkeypatch):
    android, apple = "/.well-known/assetlinks.json", "/.well-known/apple-app-site-association"
    assert client.get(android).status_code == 404 and client.get(apple).status_code == 404

    monkeypatch.setenv("NEXIS_ANDROID_CERT_SHA256", f"{CERT.lower()}, {CERT}")
    monkeypatch.setenv("APPLE_APP_ATTEST_APP_ID", "ABCDE12345.com.nexishub.app")
    (statement,) = client.get(android).json()
    assert statement["target"]["package_name"] == "com.nexishub.app"
    assert statement["target"]["sha256_cert_fingerprints"] == [CERT, CERT]
    response = client.get(apple)
    assert response.headers["content-type"].startswith("application/json")
    (detail,) = response.json()["applinks"]["details"]
    assert detail == {"appIDs": ["ABCDE12345.com.nexishub.app"], "components": [{"/": "/entrer"}]}

    monkeypatch.setenv("NEXIS_ANDROID_CERT_SHA256", f"{CERT},pas-une-empreinte")
    assert client.get(android).status_code == 404


def test_the_logos_are_those_of_the_kit():
    kit = ROOT / "docs/marque/NexisHub-logo/1-logo-horizontal/SVG"
    for name, original in (("logo-clair", "couleur-fond-clair"), ("logo-sombre", "couleur-fond-sombre")):
        served = (ROOT / f"backend/app/entree_static/{name}.svg").read_bytes()
        assert served == (kit / f"NexisHub-logo-horizontal-{original}.svg").read_bytes()
