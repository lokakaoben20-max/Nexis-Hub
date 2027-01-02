"""Catalogue complet (demande de Ben du 2026-12-27) : les 8 services qui
manquaient, les 6 services à distance et les 9 à domicile (2027-01-02), et
la publication des 118 spécialités et de leurs fiches.

Le catalogue des spécialités se publie d'un coup, au nom d'un admin : toutes
les spécialités ou aucune, et relancer ne change rien."""

# Les fixtures viennent de test_missions_specialites : leur nom revient en argument.
# ruff: noqa: F811

import json
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from backend.app import catalogue_initial
from backend.app import catalogue_services_complementaires as complement
from backend.app import catalogue_services_a_distance as distance
from backend.app import catalogue_services_a_domicile as domicile
from backend.app import profils, specialties, specialty_sheets
from backend.app.models import AdminRole, Specialty, SpecialtyChange
from backend.tests.test_missions_specialites import ADMIN, api, backend, tg  # noqa: F401 (fixtures)

ROOT = Path(__file__).resolve().parents[2]
PROPOSITION = ROOT / "docs" / "catalogue_specialites_proposition.json"
FICHES = ROOT / "docs" / "fiches_specialites.json"


def _rows():
    return json.loads(PROPOSITION.read_text(encoding="utf-8"))


def _admin(db):
    return db.query(AdminRole).first().account_id


def test_the_new_services_come_before_other_service_in_module_a(backend):
    with backend.database.SessionLocal() as db:
        services = profils.active_services(db)
        keys = [service.key for service in services]
        assert keys[-1] == complement.AUTRE
        assert keys[-24:-16] == list(complement.CLES)
        assert keys[-16:-10] == list(distance.CLES)
        assert keys[-10:-1] == list(domicile.CLES)
        assert len(keys) == 32
        assert [service.position for service in services] == list(range(1, 33))
        for service in services:
            if service.key in (*complement.CLES, *distance.CLES, *domicile.CLES):
                assert (service.module, service.requires_inspection, service.visit_fee_usd) == ("A", False, 0)
                assert service.name_fr and service.name_ln and service.name_en


def test_applying_twice_changes_nothing(backend):
    with backend.database.engine.begin() as connection:
        before = connection.execute(text("SELECT key, position FROM services ORDER BY position")).all()
        complement.appliquer(connection)
        distance.appliquer(connection)
        domicile.appliquer(connection)
        assert connection.execute(text("SELECT key, position FROM services ORDER BY position")).all() == before


def test_a_service_already_there_with_other_values_is_refused(backend):
    with backend.database.engine.begin() as connection:
        connection.execute(text("UPDATE services SET name_fr = 'Peinture et déco' WHERE key = 'service_peinture'"))
        with pytest.raises(RuntimeError, match="service_peinture"):
            complement.appliquer(connection)


def test_going_back_is_refused_once_a_new_service_is_used(backend):
    with backend.database.SessionLocal() as db:
        specialties.publish_catalogue(db, _rows(), admin_account_id=_admin(db))
        db.commit()
    with backend.database.engine.begin() as connection:
        with pytest.raises(RuntimeError, match="retour impossible"):
            complement.revenir(connection)
        with pytest.raises(RuntimeError, match="retour impossible"):
            distance.revenir(connection)
        with pytest.raises(RuntimeError, match="retour impossible"):
            domicile.revenir(connection)
        assert connection.execute(text("SELECT COUNT(*) FROM services")).scalar_one() == 32


def test_going_back_removes_unused_services_and_keeps_the_order(backend):
    with backend.database.engine.begin() as connection:
        domicile.revenir(connection)
        keys = list(connection.execute(text("SELECT key FROM services ORDER BY position")).scalars())
        assert len(keys) == 23 and keys[-7:] == [*distance.CLES, complement.AUTRE]
        distance.revenir(connection)
        keys = list(connection.execute(text("SELECT key FROM services ORDER BY position")).scalars())
        assert len(keys) == 17 and keys[-9:] == [*complement.CLES, complement.AUTRE]
        complement.revenir(connection)
        keys = list(connection.execute(text("SELECT key FROM services ORDER BY position")).scalars())
        positions = list(connection.execute(text("SELECT position FROM services ORDER BY position")).scalars())
    assert len(keys) == 9 and keys[-1] == complement.AUTRE and positions == list(range(1, 10))
    assert not set(keys) & {*complement.CLES, *distance.CLES, *domicile.CLES}


def test_the_file_names_every_specialty_in_three_languages():
    entries = specialties.catalogue_entries(_rows())
    assert len(entries) == 118
    known = {service[0] for service in (*catalogue_initial.SERVICES, *complement.SERVICES, *distance.SERVICES, *domicile.SERVICES)}
    assert {entry["service_key"] for entry in entries} <= known


def test_the_whole_catalogue_and_all_118_sheets_publish(backend):
    with backend.database.SessionLocal() as db:
        published = specialties.publish_catalogue(db, _rows(), admin_account_id=_admin(db))
        sheets, waiting = specialty_sheets.publish_file(
            db, json.loads(FICHES.read_text(encoding="utf-8")), ready_only=True,
        )
        db.commit()
        assert len(published) == 118 and len(sheets) == 118 and waiting == []
        catalogue = specialties.active_catalogue(db)
        assert sum(len(items) for items in catalogue.values()) == 118
        assert all(item["sheet"] is not None for items in catalogue.values() for item in items)
        peinture = {item["code"]: item for item in catalogue["service_peinture"]}
        assert peinture["interieure"]["names"] == {
            "fr": "Peinture intérieure", "ln": "Peinture ya kati ya ndako", "en": "Interior painting",
        }


def test_publishing_again_writes_nothing_new(backend):
    with backend.database.SessionLocal() as db:
        specialties.publish_catalogue(db, _rows(), admin_account_id=_admin(db))
        db.commit()
        changes = db.scalar(select(func.count()).select_from(SpecialtyChange))
        specialties.publish_catalogue(db, _rows(), admin_account_id=_admin(db))
        db.commit()
        assert db.scalar(select(func.count()).select_from(SpecialtyChange)) == changes == 118


@pytest.mark.parametrize("broken", [
    {"name_ln": "  "},
    {"name_en": "x" * 101},
    {"code": "Pas-Un-Code"},
    {"position": -1},
    {"modes": ["en_ligne"]},
    {"service_key": "service_inconnu"},
])
def test_one_bad_row_publishes_nothing(backend, broken):
    rows = _rows()
    rows[-1] = {**rows[-1], **broken}
    with backend.database.SessionLocal() as db:
        with pytest.raises(specialties.SpecialtyError):
            specialties.publish_catalogue(db, rows, admin_account_id=_admin(db))
        db.rollback()
        assert db.scalar(select(func.count()).select_from(Specialty)) == 0


def test_a_duplicated_row_is_refused(backend):
    rows = _rows()
    rows.append(dict(rows[0]))
    with backend.database.SessionLocal() as db:
        with pytest.raises(specialties.SpecialtyError, match="catalogue_duplicate"):
            specialties.publish_catalogue(db, rows, admin_account_id=_admin(db))


def test_only_an_admin_publishes_the_catalogue(backend):
    with backend.database.SessionLocal() as db:
        with pytest.raises(specialties.SpecialtyError, match="not_admin"):
            specialties.publish_catalogue(db, _rows(), admin_account_id=None)


def test_the_channels_see_the_new_services_and_their_specialties(backend, api):
    with backend.database.SessionLocal() as db:
        specialties.publish_catalogue(db, _rows(), admin_account_id=_admin(db))
        db.commit()
    body = api.get("/api/services", headers=tg(ADMIN)).json()
    services = {service["key"]: service for service in body["services"]}
    assert {*complement.CLES, *distance.CLES, *domicile.CLES} <= set(services)
    assert services["service_esthetique_et_ongles"]["category"] == "Beauté"
    assert all(
        item["modes"] == ["sur_place"] for key in domicile.CLES for item in services[key]["specialties"]
    )
    assert services["service_traduction"]["names"]["ln"] == "Kobongola minoko"
    assert all(
        item["modes"] == ["a_distance"] for key in distance.CLES for item in services[key]["specialties"]
    )
    assert services["service_demenagement"]["names"]["en"] == "Moving"
    assert [item["code"] for item in services["service_electromenager"]["specialties"]] == [
        "machines_laver", "refrigerateurs",
    ]
