"""Fiche « i » de chaque spécialité (Ben, 04/12) : description, Inclus, Non
inclus, versionnée. La demande garde la version que le client a vue ; une
version vue ne change jamais ; un client qui a vu une ancienne version est
renvoyé vers la nouvelle avant que la demande parte."""

# Les fixtures viennent de test_missions_specialites : leur nom revient en argument.
# ruff: noqa: F811

import pytest

from backend.app import specialty_sheets
from backend.tests.test_missions_specialites import (  # noqa: F401 (fixtures)
    GOMBE_POINT,
    api,
    backend,
    ask,
    catalogue,
    code,
    tg,
)

FIRST = {"fr": {"description": "Trouver et réparer une fuite.", "included": ["Recherche de la fuite"], "excluded": ["Carrelage"]}}
SECOND = {"fr": {"description": "Trouver et réparer une fuite.", "included": ["Recherche", "Réparation"], "excluded": []}}
ON_SITE = {"specialty_code": "fuites", "mode": "sur_place", "place_type": "house", "destination": GOMBE_POINT}


def publish_sheet(backend, version, content, code_="fuites"):
    with backend.database.SessionLocal() as db:
        sheet = specialty_sheets.publish(db, "service_plomberie", code_, version, content)
        db.commit()
        return sheet.id


def test_a_published_version_never_changes(backend, catalogue):
    first = publish_sheet(backend, "v1", FIRST)
    assert publish_sheet(backend, "v1", FIRST) == first
    with pytest.raises(specialty_sheets.SheetError, match="sheet_version_already_published"):
        publish_sheet(backend, "v1", SECOND)


@pytest.mark.parametrize("content", [
    {},
    {"ln": FIRST["fr"]},
    {"fr": {"included": ["x"], "excluded": []}},
    {"fr": {**FIRST["fr"], "included": []}},
    {"fr": {**FIRST["fr"], "description": "   "}},
    {"fr": {**FIRST["fr"], "excluded": ["x" * 301]}},
    {"fr": FIRST["fr"], "de": FIRST["fr"]},
])
def test_an_incomplete_sheet_is_refused(backend, catalogue, content):
    with pytest.raises(specialty_sheets.SheetError, match="invalid_sheet"):
        publish_sheet(backend, "v1", content)


def test_a_sheet_needs_an_existing_specialty(backend, catalogue):
    with pytest.raises(specialty_sheets.SheetError, match="unknown_specialty"):
        publish_sheet(backend, "v1", FIRST, code_="inconnue")


def test_each_specialty_shows_its_own_latest_sheet(api, backend, catalogue):
    publish_sheet(backend, "v1", FIRST)
    publish_sheet(backend, "v2", SECOND)
    services = api.get("/api/services", headers=tg(1)).json()["services"]
    plumbing = {item["code"]: item for item in next(s for s in services if s["key"] == "service_plomberie")["specialties"]}
    assert plumbing["fuites"]["sheet"] == {"version": "v2", "content": SECOND}
    # Une fiche appartient à une seule spécialité.
    assert plumbing["debouchage"]["sheet"] is None
    assert "scope" not in next(s for s in services if s["key"] == "service_plomberie")


def test_the_request_keeps_the_version_the_client_saw(api, backend, catalogue):
    publish_sheet(backend, "v1", FIRST)

    missing = ask(api, **ON_SITE)
    assert (missing.status_code, code(missing)) == (409, "sheet_version_outdated")
    created = ask(api, key="demande-fiche", sheet_version="v1", **ON_SITE)
    assert created.status_code == 200, created.text
    assert created.json()["mission"]["specialty_sheet"] == {"version": "v1", "content": FIRST}

    publish_sheet(backend, "v2", SECOND)
    outdated = ask(api, sheet_version="v1", **ON_SITE)
    assert (outdated.status_code, code(outdated)) == (409, "sheet_version_outdated")
    # Le rejeu de la demande déjà créée rend la même mission et sa copie,
    # même après la nouvelle version.
    replay = ask(api, key="demande-fiche", sheet_version="v1", **ON_SITE)
    assert replay.status_code == 200, replay.text
    assert replay.json()["created"] is False
    assert replay.json()["mission"]["specialty_sheet"] == {"version": "v1", "content": FIRST}


def test_a_specialty_without_sheet_needs_no_version(api, catalogue):
    created = ask(api, **{**ON_SITE, "specialty_code": "debouchage"})
    assert created.status_code == 200, created.text
    assert created.json()["mission"]["specialty_sheet"] is None
    invented = ask(api, sheet_version="v1", **{**ON_SITE, "specialty_code": "debouchage"})
    assert (invented.status_code, code(invented)) == (409, "sheet_version_outdated")


def test_a_request_without_specialty_cannot_name_a_sheet(api):
    refused = ask(api, sheet_version="v1", destination=GOMBE_POINT, place_type="house")
    assert (refused.status_code, code(refused)) == (409, "sheet_version_outdated")
