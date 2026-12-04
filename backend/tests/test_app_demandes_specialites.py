"""App mobile : vraie demande avec spécialité, mode et lieu (`POST /missions`)
et besoin hors liste envoyé à l'équipe (`POST /me/service-requests`).

Mêmes règles que les bots (crud.add_mission) : seuls les prestataires qui ont
choisi cette spécialité, ce mode et ce lieu sont prévenus ; un besoin hors
liste ne crée ni mission, ni alerte, ni mouvement d'argent.
"""

# Les fixtures viennent de test_app_public_api : leur nom revient en argument.
# ruff: noqa: F811

from sqlalchemy import func, select

from backend.app import ledger, profils, specialties, specialty_sheets
from backend.app.models import BotMission, ClientServiceRequest, LedgerEntry, MissionAlert
from backend.tests import profils_de_test
from test_app_public_api import API, VERSION, alerts, bearer, client, env, login  # noqa: F401
from test_app_sessions import Phone

ADMIN = 900
POINT = {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu après la poste"}
IDENTITY = {"first_name": "Grâce", "last_name": "Mbuyi", "commune": "Gombe"}


def _catalogue(database):
    """« fuites » sur place ou à distance ; deux plombiers : l'un fait les
    fuites dans les maisons, l'autre le débouchage dans les bureaux."""
    with database.SessionLocal() as db:
        admin = profils_de_test.admin(db, ADMIN)
        db.commit()
        admin_account = admin.account_id
        for code, modes in (("fuites", ["sur_place", "a_distance"]), ("debouchage", ["sur_place"])):
            specialties.publish(
                db, admin_account_id=admin_account, service_key="service_plomberie", code=code,
                names={"fr": code, "ln": code, "en": code}, position=1, is_active=True, modes=modes, diagnostic="requis",
            )
        db.commit()
        for telegram_id, code, places in ((701, "fuites", ["house"]), (702, "debouchage", ["office"])):
            provider = profils_de_test.provider(db, telegram_id, services=("service_plomberie",))
            profils.set_provider_specialties(db, provider.account_id, [{
                "service_key": "service_plomberie", "specialty_code": code, "modes": ["sur_place"], "place_types": places,
            }])
            db.commit()


def _client(client, database):
    tokens = login(client, database, Phone())
    assert client.put(f"{API}/me/profile", json=IDENTITY, headers=bearer(tokens)).status_code == 200
    return tokens


def _alerted(database, mission_id):
    with database.SessionLocal() as db:
        return sorted(
            ledger.telegram_id_of(db, alert.provider_account_id)
            for alert in db.scalars(select(MissionAlert).where(MissionAlert.mission_id == mission_id))
        )


def test_the_catalog_gives_the_published_specialties_and_place_types(client, env):
    database, _ = env
    _catalogue(database)
    body = client.get(f"{API}/catalog", headers=VERSION).json()
    codes = [(item["code"], item["modes"]) for item in body["specialties"]["service_plomberie"]]
    assert sorted(codes) == [("debouchage", ["sur_place"]), ("fuites", ["sur_place", "a_distance"])]
    assert "service_nettoyage" not in body["specialties"]
    assert "house" in body["place_types"]


def test_a_request_from_the_app_alerts_only_the_matching_provider(client, env, alerts):
    database, _ = env
    _catalogue(database)
    tokens = _client(client, database)
    request = {
        "creation_key": "app-demande-0001", "service": "service_plomberie", "commune": "Gombe",
        "description": "Fuite sous l'évier", "specialty_code": "fuites", "mode": "sur_place",
        "place_type": "house", "destination": POINT,
    }
    created = client.post(f"{API}/missions", json=request, headers=bearer(tokens))
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["created"] is True and body["alerted_provider_count"] == 1
    mission = body["mission"]
    assert (mission["specialty_code"], mission["mode"], mission["place_type"]) == ("fuites", "sur_place", "house")
    assert "telegram_id" not in str(body)
    assert _alerted(database, mission["mission_id"]) == [701]

    again = client.post(f"{API}/missions", json=request, headers=bearer(tokens))
    assert again.status_code == 200 and again.json()["created"] is False
    assert again.json()["mission"]["mission_id"] == mission["mission_id"]
    reused = client.post(f"{API}/missions", json={**request, "specialty_code": "debouchage"}, headers=bearer(tokens))
    assert (reused.status_code, reused.json()["detail"]["code"]) == (409, "creation_key_reused")

    missing = client.post(f"{API}/missions", json={**request, "creation_key": "app-demande-0002", "specialty_code": None, "mode": None}, headers=bearer(tokens))
    assert (missing.status_code, missing.json()["detail"]["code"]) == (400, "specialty_required")
    with database.SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(BotMission)) == 1


def test_a_remote_request_has_no_place_and_ignores_the_commune(client, env, alerts):
    database, _ = env
    _catalogue(database)
    with database.SessionLocal() as db:
        remote = profils_de_test.provider(db, 703, services=("service_plomberie",), communes=("Limete",))
        profils.set_provider_specialties(db, remote.account_id, [{
            "service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["a_distance"], "place_types": [],
        }])
        db.commit()
    tokens = _client(client, database)
    request = {
        "creation_key": "app-distance-0001", "service": "service_plomberie", "commune": "Gombe",
        "specialty_code": "fuites", "mode": "a_distance",
    }
    with_place = client.post(f"{API}/missions", json={**request, "destination": POINT}, headers=bearer(tokens))
    assert (with_place.status_code, with_place.json()["detail"]["code"]) == (400, "remote_mission_has_no_place")
    created = client.post(f"{API}/missions", json=request, headers=bearer(tokens))
    assert created.status_code == 200, created.text
    assert _alerted(database, created.json()["mission"]["mission_id"]) == [703]


def test_a_request_needs_a_signed_up_client_and_a_session(client, env, alerts):
    database, _ = env
    _catalogue(database)
    request = {"creation_key": "app-x-0001", "service": "service_plomberie", "commune": "Gombe",
               "specialty_code": "fuites", "mode": "a_distance"}
    assert client.post(f"{API}/missions", json=request, headers=VERSION).status_code == 401
    tokens = login(client, database, Phone())
    refused = client.post(f"{API}/missions", json=request, headers=bearer(tokens))
    assert (refused.status_code, refused.json()["detail"]["code"]) == (403, "client_profile_required")


def test_a_missing_specialty_goes_to_the_team_without_mission_alert_or_money(client, env, alerts):
    database, _ = env
    _catalogue(database)
    tokens = _client(client, database)
    need = {"service_key": "service_plomberie", "requested_specialty": "Détection acoustique",
            "description": "Chercher une fuite invisible derrière une cloison."}
    path = f"{API}/me/service-requests"
    without_key = client.post(path, json=need, headers=bearer(tokens))
    assert (without_key.status_code, without_key.json()["detail"]["code"]) == (400, "idempotency_key_required")

    headers = {**bearer(tokens), "Idempotency-Key": "app-besoin-0001"}
    sent = client.post(path, json=need, headers=headers)
    assert sent.status_code == 200, sent.text
    entry = sent.json()["service_request"]
    assert (entry["service_key"], entry["requested_specialty"], entry["status"]) == (
        "service_plomberie", "Détection acoustique", "pending",
    )
    replay = client.post(path, json=need, headers=headers)
    assert replay.status_code == 200 and replay.json() == sent.json()
    other = client.post(path, json={**need, "description": "Une autre description du besoin."}, headers=headers)
    assert (other.status_code, other.json()["detail"]["code"]) == (409, "idempotency_key_reused")

    with database.SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(ClientServiceRequest)) == 1
        assert db.scalar(select(func.count()).select_from(BotMission)) == 0
        assert db.scalar(select(func.count()).select_from(MissionAlert)) == 0
        assert db.scalar(select(func.count()).select_from(LedgerEntry)) == 0


def test_the_app_shows_each_specialty_sheet_and_the_request_keeps_the_one_seen(client, env, alerts):
    database, _ = env
    _catalogue(database)
    content = {"fr": {"description": "Trouver la fuite.", "included": ["Recherche"], "excluded": ["Carrelage"]}}
    with database.SessionLocal() as db:
        specialty_sheets.publish(db, "service_plomberie", "fuites", "v1", content)
        db.commit()
    catalog = client.get(f"{API}/catalog", headers=VERSION).json()["specialties"]["service_plomberie"]
    sheets = {item["code"]: item["sheet"] for item in catalog}
    assert sheets == {"fuites": {"version": "v1", "content": content}, "debouchage": None}

    tokens = _client(client, database)
    request = {
        "creation_key": "app-fiche-0001", "service": "service_plomberie", "commune": "Gombe",
        "specialty_code": "fuites", "mode": "sur_place", "place_type": "house", "destination": POINT,
    }
    outdated = client.post(f"{API}/missions", json=request, headers=bearer(tokens))
    assert (outdated.status_code, outdated.json()["detail"]["code"]) == (409, "sheet_version_outdated")
    created = client.post(f"{API}/missions", json={**request, "sheet_version": "v1"}, headers=bearer(tokens))
    assert created.status_code == 200, created.text
    assert created.json()["mission"]["specialty_sheet"] == {"version": "v1", "content": content}
