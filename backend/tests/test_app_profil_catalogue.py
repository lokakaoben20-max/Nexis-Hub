"""App mobile, lot 1 : catalogue, inscription et profil client
(`GET /catalog`, `GET /me`, `PUT /me/profile` dans backend/app/public.py).

Ce qui est vérifié : le catalogue de l'app est celui des bots, avec les 24
communes de Kinshasa et plus « Autre commune » ; l'inscription enregistre
prénom, nom, commune et case cochée dans une seule transaction (rien sans la
case, rien de partiel sur un refus) ; rejouer la même demande ne crée rien ;
le profil d'un autre compte n'est jamais touché.
"""

# Les fixtures viennent de test_app_public_api : leur nom revient en argument.
# ruff: noqa: F811

import pytest
from sqlalchemy import select

from backend.app import catalogue_communes_kinshasa, conditions, ledger
from backend.app.models import ClientProfile, LegalAcceptance
from backend.tests import profils_de_test
from test_app_public_api import API, BOT_KEY, VERSION, alerts, bearer, client, env, login, publish_terms  # noqa: F401
from test_app_sessions import Phone

IDENTITY = {"first_name": "  Grâce  ", "last_name": "Mbuyi", "commune": "Kasa-Vubu"}
CGU_V1 = [{"document_key": "cgu", "version": "v1"}]


def _profiles(database):
    with database.SessionLocal() as db:
        return [(row.first_name, row.last_name, row.commune) for row in db.scalars(select(ClientProfile))]


def _acceptances(database):
    with database.SessionLocal() as db:
        return [(row.role, row.surface) for row in db.scalars(select(LegalAcceptance))]


# --- Catalogue -----------------------------------------------------------------


def test_the_catalog_lists_the_24_communes_of_kinshasa_and_no_other(client):
    response = client.get(f"{API}/catalog", headers=VERSION)

    assert response.status_code == 200, response.text
    communes = response.json()["communes"]
    assert communes == list(catalogue_communes_kinshasa.COMMUNES)
    assert len(communes) == 24 and "Autre commune" not in communes


def test_the_catalog_gives_the_services_of_the_bots_in_three_languages(client):
    body = client.get(f"{API}/catalog", headers=VERSION).json()

    plumbing = body["services"][0]
    assert plumbing == {
        "key": "service_plomberie",
        "names": {"fr": "Plomberie", "ln": "Plomberie", "en": "Plumbing"},
        "category": "Maison",
        "module": "B",
        "requires_inspection": True,
        "visit_fee_usd": "5.00",
    }
    from backend.app import profils

    assert body["client_excluded_services"] == list(profils.CLIENT_EXCLUDED_SERVICES)
    assert body["provider_max_services"] == profils.MAX_PROVIDER_SERVICES


def test_the_catalog_needs_a_current_app_version(client):
    assert client.get(f"{API}/catalog").status_code == 400
    assert client.get(f"{API}/catalog", headers={"X-App-Version": "0.9"}).status_code == 426


def test_the_bot_catalog_has_the_same_communes(client, env, monkeypatch):
    """Une seule liste : celle que lisent Telegram, WhatsApp et la Mini App."""
    from fastapi.testclient import TestClient

    from backend.app import main

    database, _ = env
    # main peut déjà avoir importé la fabrique de sessions d'une base de test
    # précédente. Les deux API doivent consulter la même base jetable.
    monkeypatch.setattr(main, "SessionLocal", database.SessionLocal)
    bot = TestClient(main.app)
    bot_catalog = bot.get("/api/services", headers={"X-API-Key": BOT_KEY})
    app_catalog = client.get(f"{API}/catalog", headers=VERSION)

    assert bot_catalog.status_code == 200, bot_catalog.text
    assert app_catalog.status_code == 200, app_catalog.text
    expected = list(catalogue_communes_kinshasa.COMMUNES)
    assert bot_catalog.json()["communes"] == app_catalog.json()["communes"] == expected


# --- Inscription ------------------------------------------------------------------


@pytest.mark.conditions_reelles
def test_signing_up_saves_the_profile_and_the_ticked_box_together(client, env, alerts):
    database, _ = env
    publish_terms(database, "cgu", "v1")
    publish_terms(database, "conditions_prestataires", "v1")
    tokens = login(client, database, Phone())
    assert client.get(f"{API}/me", headers=bearer(tokens)).json()["profile"] is None

    response = client.put(f"{API}/me/profile", json={**IDENTITY, "terms": CGU_V1}, headers=bearer(tokens))

    assert response.status_code == 200, response.text
    assert response.json()["profile"] == {
        "first_name": "Grâce", "last_name": "Mbuyi", "commune": "Kasa-Vubu", "pseudo": None, "needs": [],
    }
    assert response.json()["roles"] == ["client"]
    assert _acceptances(database) == [("client", "app")]
    assert client.get(f"{API}/me/terms", headers=bearer(tokens)).json()["missing"] == []


@pytest.mark.conditions_reelles
def test_no_profile_without_the_ticked_box(client, env, alerts):
    database, _ = env
    publish_terms(database, "cgu", "v1")
    tokens = login(client, database, Phone())

    missing = client.put(f"{API}/me/profile", json=IDENTITY, headers=bearer(tokens))
    outdated = client.put(
        f"{API}/me/profile", json={**IDENTITY, "terms": [{"document_key": "cgu", "version": "v0"}]}, headers=bearer(tokens)
    )

    assert missing.status_code == 409 and missing.json()["detail"]["code"] == "terms_not_accepted"
    assert outdated.status_code == 404
    assert _profiles(database) == []
    assert _acceptances(database) == []
    assert client.get(f"{API}/me", headers=bearer(tokens)).json()["roles"] == []


@pytest.mark.conditions_reelles
def test_signing_up_twice_with_the_same_answer_creates_nothing_more(client, env, alerts):
    database, _ = env
    publish_terms(database, "cgu", "v1")
    tokens = login(client, database, Phone())

    first = client.put(f"{API}/me/profile", json={**IDENTITY, "terms": CGU_V1}, headers=bearer(tokens))
    again = client.put(f"{API}/me/profile", json={**IDENTITY, "terms": CGU_V1}, headers=bearer(tokens))

    assert first.json() == again.json()
    assert _profiles(database) == [("Grâce", "Mbuyi", "Kasa-Vubu")]
    assert _acceptances(database) == [("client", "app")]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"commune": "Paris"}, "unknown_commune"),
        ({"commune": "Autre commune"}, "unknown_commune"),
        ({"first_name": "   "}, "invalid_name"),
        ({"last_name": ""}, "invalid_name"),
    ],
)
def test_a_refused_profile_writes_nothing(client, env, alerts, change, code):
    database, _ = env
    tokens = login(client, database, Phone())

    response = client.put(f"{API}/me/profile", json={**IDENTITY, **change}, headers=bearer(tokens))

    assert (response.status_code, response.json()["detail"]["code"]) == (400, code)
    assert _profiles(database) == []
    assert client.get(f"{API}/me", headers=bearer(tokens)).json()["roles"] == []


def test_updating_the_profile_changes_only_my_account(client, env, alerts):
    database, _ = env
    with database.SessionLocal() as db:
        profils_de_test.client(db, 777)  # quelqu'un d'autre, inscrit par Telegram
        db.commit()
    tokens = login(client, database, Phone(), telegram_id=601)
    client.put(f"{API}/me/profile", json=IDENTITY, headers=bearer(tokens))

    response = client.put(
        f"{API}/me/profile", json={"first_name": "Grâce", "last_name": "Mbuyi", "commune": "Gombe"}, headers=bearer(tokens)
    )

    assert response.json()["profile"]["commune"] == "Gombe"
    with database.SessionLocal() as db:
        mine = ledger.account_id_for(db, ledger.TELEGRAM, 601)
        other = ledger.account_id_for(db, ledger.TELEGRAM, 777)
        assert db.get(ClientProfile, mine).commune == "Gombe"
        assert (db.get(ClientProfile, other).last_name, db.get(ClientProfile, other).commune) == (None, None)


def test_a_telegram_client_signs_in_to_the_app_and_completes_the_profile(client, env, alerts):
    """Client inscrit par le bot (prénom seulement) : l'app le reconnaît, puis
    il ajoute son nom et sa commune."""
    database, _ = env
    with database.SessionLocal() as db:
        profils_de_test.client(db, 601)
        db.commit()
    tokens = login(client, database, Phone(), telegram_id=601)

    me = client.get(f"{API}/me", headers=bearer(tokens)).json()
    assert me["roles"] == ["client"] and me["profile"]["last_name"] is None and me["profile"]["commune"] is None

    done = client.put(f"{API}/me/profile", json=IDENTITY, headers=bearer(tokens))
    assert done.json()["profile"]["commune"] == "Kasa-Vubu"


def test_the_profile_needs_a_session(client):
    assert client.put(f"{API}/me/profile", json=IDENTITY, headers=VERSION).status_code == 401


def test_conditions_module_still_knows_the_app_surface():
    assert conditions.SURFACES_BY_CHANNEL["app"] == ("app",)


@pytest.mark.conditions_reelles
def test_my_legal_documents_say_when_i_accepted_them(client, env, alerts):
    database, _ = env
    publish_terms(database, "cgu", "v1")
    publish_terms(database, "conditions_prestataires", "v1")
    tokens = login(client, database, Phone())

    before = client.get(f"{API}/me/legal", headers=bearer(tokens)).json()["documents"]
    client.put(f"{API}/me/profile", json={**IDENTITY, "terms": CGU_V1}, headers=bearer(tokens))
    after = client.get(f"{API}/me/legal", headers=bearer(tokens)).json()["documents"]

    # Client seulement : les CGU, pas les conditions des prestataires.
    assert [(item["document_key"], item["version"], item["accepted_at"]) for item in before] == [("cgu", "v1", None)]
    assert [(item["document_key"], item["version"]) for item in after] == [("cgu", "v1")]
    assert after[0]["accepted_at"] is not None


def test_my_legal_documents_need_a_session(client):
    assert client.get(f"{API}/me/legal", headers=VERSION).status_code == 401


def test_the_nickname_and_the_needs_follow_the_person_to_another_phone(client, env, alerts):
    database, _ = env
    tokens = login(client, database, Phone())
    choice = {"pseudo": "  Papa   Ben ", "needs": ["service_plomberie", "service_nettoyage", "service_plomberie"]}

    saved = client.put(f"{API}/me/profile", json={**IDENTITY, **choice}, headers=bearer(tokens)).json()["profile"]
    assert saved["pseudo"] == "Papa Ben" and saved["needs"] == ["service_plomberie", "service_nettoyage"]

    # Une version de l'app qui ne les connaît pas ne les efface pas.
    client.put(f"{API}/me/profile", json={**IDENTITY, "commune": "Gombe"}, headers=bearer(tokens))
    other = login(client, database, Phone())
    kept = client.get(f"{API}/me", headers=bearer(other)).json()["profile"]
    assert (kept["pseudo"], kept["needs"], kept["commune"]) == ("Papa Ben", saved["needs"], "Gombe")

    # Les caractères invisibles sont retirés (sens d'écriture, largeur nulle).
    hidden = client.put(f"{API}/me/profile", json={**IDENTITY, "pseudo": "Nexis\u200b \u202eBen"}, headers=bearer(tokens))
    assert hidden.json()["profile"]["pseudo"] == "Nexis Ben"

    # Vides : effacés.
    emptied = client.put(f"{API}/me/profile", json={**IDENTITY, "pseudo": " ", "needs": []}, headers=bearer(tokens))
    assert (emptied.json()["profile"]["pseudo"], emptied.json()["profile"]["needs"]) == (None, [])


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"pseudo": "x" * 41}, "invalid_pseudo"),
        ({"needs": ["service_inconnu"]}, "unknown_service"),
        ({"needs": ["service_autre"]}, "unknown_service"),
    ],
)
def test_a_wrong_nickname_or_need_writes_nothing(client, env, alerts, change, code):
    database, _ = env
    tokens = login(client, database, Phone())

    response = client.put(f"{API}/me/profile", json={**IDENTITY, **change}, headers=bearer(tokens))

    assert (response.status_code, response.json()["detail"]["code"]) == (400, code)
    assert _profiles(database) == []
