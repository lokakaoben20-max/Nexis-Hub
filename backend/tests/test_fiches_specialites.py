"""Fiche « i » de chaque spécialité (Ben, 04/12) : description, Inclus, Non
inclus, versionnée. La demande garde la version que le client a vue ; une
version vue ne change jamais ; un client qui a vu une ancienne version est
renvoyé vers la nouvelle avant que la demande parte."""

# Les fixtures viennent de test_missions_specialites : leur nom revient en argument.
# ruff: noqa: F811

import json
from pathlib import Path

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


# --- Fichier livré par Nexa, relu par Ben (04/12) ----------------------------

ROOT = Path(__file__).resolve().parents[2]


def test_the_delivered_file_has_one_valid_sheet_per_catalogue_specialty():
    document = json.loads((ROOT / "docs" / "fiches_specialites.json").read_text(encoding="utf-8"))
    proposed = json.loads((ROOT / "docs" / "catalogue_specialites_proposition.json").read_text(encoding="utf-8"))
    sheets = specialty_sheets.entries(document)
    assert {(item["service_key"], item["code"]) for item in sheets} == {
        (item["service_key"], item["code"]) for item in proposed
    }
    assert len(sheets) == len(proposed) == 118
    for item in sheets:
        content = specialty_sheets.checked_content(item["content"])
        # Relues dans les trois langues : aucune ne manque.
        assert set(content) == {"fr", "ln", "en"}, item["code"]


def test_a_file_is_published_whole_or_not_at_all(backend, catalogue):
    good = {"service_key": "service_plomberie", "code": "fuites", "version": "v1", "content": FIRST}
    broken = {"service_key": "service_plomberie", "code": "inconnue", "version": "v1", "content": FIRST}
    with backend.database.SessionLocal() as db:
        with pytest.raises(specialty_sheets.SheetError, match="unknown_specialty"):
            specialty_sheets.publish_file(db, {"schema_version": 1, "fiches": [good, broken]})
        db.rollback()
        assert specialty_sheets.current_sheets(db) == {}
        twice = {"schema_version": 1, "fiches": [good, good]}
        with pytest.raises(specialty_sheets.SheetError, match="invalid_sheet_file"):
            specialty_sheets.publish_file(db, twice)
        published, waiting = specialty_sheets.publish_file(db, {"schema_version": 1, "fiches": [good]})
        db.commit()
        assert ([sheet.version for sheet in published], waiting) == (["v1"], [])
        # Republier le même fichier ne change rien.
        again, _ = specialty_sheets.publish_file(db, {"schema_version": 1, "fiches": [good]})
        assert again[0].id == published[0].id
        # Seulement les prêtes : la spécialité absente est nommée, pas publiée.
        ready, waiting = specialty_sheets.publish_file(
            db, {"schema_version": 1, "fiches": [good, broken]}, ready_only=True,
        )
        assert ([sheet.id for sheet in ready], waiting) == ([published[0].id], ["service_plomberie/inconnue"])


def test_the_delivered_file_publishes_on_the_specialties_already_in_the_catalogue(backend):
    """Les spécialités des services qui existent déjà sont publiées, puis le
    fichier livré : leurs fiches partent, les autres sont nommées en attente."""
    from backend.app import profils, specialties
    from backend.app.models import AdminRole

    proposed = json.loads((ROOT / "docs" / "catalogue_specialites_proposition.json").read_text(encoding="utf-8"))
    document = json.loads((ROOT / "docs" / "fiches_specialites.json").read_text(encoding="utf-8"))
    with backend.database.SessionLocal() as db:
        admin = db.query(AdminRole).first().account_id
        services = {service.key for service in profils.active_services(db)}
        ready = [item for item in proposed if item["service_key"] in services]
        for item in ready:
            specialties.publish(
                db, admin_account_id=admin, service_key=item["service_key"], code=item["code"],
                names={"fr": item["name_fr"], "ln": item["name_fr"], "en": item["name_fr"]},
                position=item["position"], is_active=True, modes=item["modes"], diagnostic=item["diagnostic"],
            )
        published, waiting = specialty_sheets.publish_file(db, document, ready_only=True)
        db.commit()
        assert {(sheet.service_key, sheet.specialty_code) for sheet in published} == {
            (item["service_key"], item["code"]) for item in ready
        }
        assert len(published) + len(waiting) == 118
