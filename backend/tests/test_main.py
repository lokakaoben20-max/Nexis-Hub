import importlib
import itertools
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.main import app  # noqa: E402
from backend.tests import boite_envoi, profils_de_test  # noqa: E402

client = TestClient(app)

# Clé factice utilisée par tous les tests authentifiés - jamais la vraie
# BACKEND_API_KEY_TELEGRAM de .env, qui n'est ni lue ni nécessaire ici.
TEST_API_KEY = "test-backend-api-key-not-a-secret"


def _reload_backend_with_db(monkeypatch, backend_db_url):
    monkeypatch.setenv("DATABASE_URL", backend_db_url)
    monkeypatch.setenv("BACKEND_API_KEY_TELEGRAM", TEST_API_KEY)

    database_module = importlib.reload(importlib.import_module("backend.app.database"))
    importlib.reload(importlib.import_module("backend.app.models"))
    backend_main = importlib.reload(importlib.import_module("backend.app.main"))
    # Base jetable : tables créées d'un coup (une vraie base passe par Alembic).
    database_module.init_db()
    # Les tâches (alertes aux admins, notifications) ouvrent leur propre
    # session : elles doivent viser la même base jetable.
    from backend.app import tasks

    monkeypatch.setattr(tasks, "SessionLocal", database_module.SessionLocal)
    return backend_main, database_module


def _grant_admin(database_module, *telegram_ids):
    """Rôle admin en base, comme `python -m backend.app.admins ajouter`."""
    with database_module.SessionLocal() as db:
        for telegram_id in telegram_ids:
            profils_de_test.admin(db, telegram_id)


def _fund(test_client, mission_id, quote_id, method="mobile_money", client=42):
    """Le client 42 accepte le devis (rejeu sans effet s'il l'est déjà), puis
    `client` paie la mission sur ce devis. Mobile Money : par une intention de
    paiement, confirmée ici tout de suite par l'agrégateur simulé ; wallet :
    paiement direct. Montant et prestataire sont ceux du devis."""
    test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))
    path = "fund" if method == "wallet" else "payment-intents"
    payload = {"method": "wallet", "quote_id": quote_id} if method == "wallet" else {
        "quote_id": quote_id, "phone": "+243810000000", "operator": "mpesa"
    }
    return test_client.post(f"/api/bot/missions/{mission_id}/{path}", json=payload, headers=_as(client))


def _credit_client_wallet(database_module, telegram_id, amount, currency="USD"):
    from backend.app import ledger

    with database_module.SessionLocal() as db:
        account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id, create=True)
        ledger.record_opening_balance(db, account_id, currency, amount)
        db.commit()



def _as(telegram_id):
    """En-têtes d'une action faite au nom d'une personne connue par Telegram."""
    return {"X-Actor-Channel": "telegram", "X-Actor-Id": str(telegram_id)}

def _me(test_client, telegram_id):
    """Profil de cette personne, lu à son nom (comme le bot pour elle)."""
    response = test_client.get("/api/me/profile", headers=_as(telegram_id))
    assert response.status_code == 200, response.json()
    return response.json()


def _my_missions(test_client, telegram_id, role):
    return test_client.get(f"/api/me/missions?role={role}", headers=_as(telegram_id)).json()["missions"]


def _authed_client(backend_main):
    """TestClient qui envoie X-API-Key sur chaque requête, sans toucher aux
    54 appels test_client.get/post/patch existants."""
    test_client = TestClient(backend_main.app)
    test_client.headers["X-API-Key"] = TEST_API_KEY
    return test_client


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_a_profile_is_read_only_by_its_owner(tmp_path, monkeypatch, backend_db_url):
    """Plus de lecture d'un profil par identifiant dans l'adresse : chacun lit
    le sien, au nom de l'acteur. Une personne inconnue est « guest »."""
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        assert test_client.get("/api/profile/12345").status_code == 404
        payload = _me(test_client, 12345)
        assert payload["profile_type"] == "guest"
        assert payload["client"] is None
        assert payload["provider"] is None


def test_backend_state_persists_to_db(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        response = test_client.put(
            "/api/me/client-profile",
            json={"first_name": "Alice", "phone_number": "+243800000777", "language": "fr"},
            headers=_as(777),
        )
        assert response.status_code == 200
        assert response.json()["client"]["phone_number"] == "+243800000777"

    # A fresh session against the same DB file must still see the row.
    with database_module.SessionLocal() as db:
        from backend.tests import profils_de_test

        user = profils_de_test.client_of(db, 777)
        assert user is not None
        assert user.phone_number == "+243800000777"


def test_mission_lifecycle_round_trip(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, urgent=True)
        # "pending" dès la création (et non None) : parité avec le défaut SQL
        # de db.py légataire (`status TEXT DEFAULT 'pending'`), et signal
        # nécessaire aux tâches Celery de la Phase 2 (relances : "mission
        # encore sans devis"). Après le devis : "quoted".
        assert test_client.get(f"/api/bot/missions/{mission_id}", headers=_as(42)).json()["mission"]["status"] == "quoted"

        payment_response = _fund(test_client, mission_id=mission_id, quote_id=quote_id)
        assert payment_response.status_code == 200
        assert payment_response.json()["mission"]["status"] == "confirmed"
        assert payment_response.json()["mission"]["payment_status"] == "paid_escrow"
        # Urgence lue sur la mission : commission de 15 %.
        assert payment_response.json()["money"]["funding"]["commission"] == "15.00"

        missions = _my_missions(test_client, 42, "client")
        assert len(missions) == 1
        assert missions[0]["payment_status"] == "paid_escrow"


TEST_ADMIN = 990001


def _register_provider(test_client, telegram_id, services, communes, verified=True, **overrides):
    """Inscrit le prestataire à son nom (comme le bot), puis (par défaut) le
    fait valider par un admin : seul un prestataire vérifié est disponible."""
    payload = {
        "full_name": overrides.pop("full_name", f"Provider {telegram_id}"),
        "phone_number": "+243800000000",
        "services": services,
        "communes": communes,
    }
    response = test_client.put("/api/me/provider-profile", json=payload, headers=_as(telegram_id))
    assert response.status_code == 200, response.json()
    if verified:
        # Validation de l'équipe, par la règle du backend (sans ajouter
        # d'admin, qui recevrait les alertes des tests).

        with importlib.import_module("backend.app.database").SessionLocal() as db:
            profils_de_test.verify(db, response.json()["account_id"])
            db.commit()
        response = test_client.get("/api/me/profile", headers=_as(telegram_id))
    return response.json()["provider"]


def _register_client(test_client, telegram_id, first_name="Client"):
    response = test_client.put("/api/me/client-profile", json={"first_name": first_name}, headers=_as(telegram_id))
    assert response.status_code == 200, response.json()
    return response.json()["client"]


def test_provider_module_is_computed_from_services(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        plumbing = _register_provider(test_client, 1, ["service_plomberie"], ["Gombe"])
        assert plumbing["module"] == "B"

        painting = _register_provider(test_client, 2, ["service_nettoyage"], ["Gombe"])
        assert painting["module"] == "A"


def test_provider_registration_never_changes_the_status(tmp_path, monkeypatch, backend_db_url):
    """Avant : une réinscription remettait le prestataire « disponible », même
    non vérifié, refusé ou en pause. Maintenant le statut ne bouge pas, sauf
    un prestataire refusé qui redépose une demande (en attente)."""
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        new = _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"], verified=False)
        assert new["status"] == "pending_verification"
        again = _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"], verified=False)
        assert again["status"] == "pending_verification"

        _register_provider(test_client, 2, ["service_nettoyage"], ["Gombe"])
        assert test_client.patch("/api/me/provider-profile/status", json={"status": "offline"}, headers=_as(2)).status_code == 200
        assert _register_provider(test_client, 2, ["service_nettoyage"], ["Lemba"], verified=False)["status"] == "offline"

        pending = _register_provider(test_client, 3, ["service_nettoyage"], ["Gombe"], verified=False)
        _grant_admin(importlib.import_module("backend.app.database"), TEST_ADMIN)
        assert test_client.post(f"/api/admin/providers/{pending['account_id']}/reject", headers=_as(TEST_ADMIN)).status_code == 200
        assert _register_provider(test_client, 3, ["service_nettoyage"], ["Gombe"], verified=False)["status"] == "pending_verification"


def test_matching_filters_by_service_commune_and_ranks_by_score(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"])  # matches, default score
        _register_provider(test_client, 2, ["service_nettoyage"], ["Lemba"])  # wrong commune
        _register_provider(test_client, 3, ["service_plomberie"], ["Gombe"])  # wrong service
        _register_provider(test_client, 4, ["service_nettoyage"], ["Gombe"])  # low score
        _register_provider(test_client, 5, ["service_nettoyage"], ["Gombe"])  # high score

        with database_module.SessionLocal() as db:
            from backend.tests.profils_de_test import provider_of

            low = provider_of(db, 4)
            low.badge = "pending"
            low.average_rating = 1.0
            high = provider_of(db, 5)
            high.badge = "partner"
            high.average_rating = 5.0
            high.success_rate = 100
            high.total_missions = 10  # au-delà du seuil : le bonus fiabilité s'applique
            db.commit()

        assert _alerted_for_new_mission(test_client) == [5, 4, 1]


def test_perfect_success_rate_gives_no_bonus_without_enough_missions(tmp_path, monkeypatch, backend_db_url):
    """Un prestataire sans historique ne doit pas être classé comme un vétéran irréprochable."""
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"])  # neuf, success_rate 100 par défaut
        _register_provider(test_client, 2, ["service_nettoyage"], ["Gombe"])  # expérimenté

        with database_module.SessionLocal() as db:
            from backend.tests.profils_de_test import provider_of

            veteran = provider_of(db, 2)
            veteran.success_rate = 100.0
            veteran.total_missions = 5
            db.commit()

        assert _alerted_for_new_mission(test_client)[0] == 2


_CREATION_KEYS = itertools.count(1)


def _alerted_for_new_mission(test_client, client=42, service="service_nettoyage", commune="Gombe"):
    """Prestataires que le backend prévient d'une nouvelle mission, dans l'ordre."""
    response = test_client.post(
        "/api/bot/missions",
        json={
            "creation_key": f"demande-{next(_CREATION_KEYS)}",
            "service": service,
            "commune": commune,
            "destination": {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu après la poste"},
        },
        headers=_as(client),
    )
    assert response.status_code == 200, response.json()
    return response.json()["alerted_provider_telegram_ids"]


def _create_mission(test_client, client=42, alert=(7,), key=None, **fields):
    """Mission créée par le backend pour le client `client`. Les prestataires
    `alert` sont inscrits et vérifiés pour ce service et cette commune avant
    (s'ils ne l'étaient pas) : le backend les choisit alors. Renvoie le numéro
    attribué par le backend."""
    payload = {
        "creation_key": key or f"demande-{next(_CREATION_KEYS)}",
        "service": "service_nettoyage",
        "commune": "Gombe",
        "currency": "USD",
        "description": "Peindre le salon",
        "urgent": False,
        "destination": {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu après la poste"},
        **fields,
    }
    for provider_telegram_id in alert:
        _ensure_provider(test_client, provider_telegram_id, payload["service"], payload["commune"])
    response = test_client.post("/api/bot/missions", json=payload, headers=_as(client))
    assert response.status_code == 200, response.json()
    return response.json()["mission"]["mission_id"]


def _ensure_provider(test_client, telegram_id, service, commune):
    """Prestataire vérifié qui fait ce service dans cette commune (ajoutés à
    son profil s'il existe déjà)."""
    me = test_client.get("/api/me/profile", headers=_as(telegram_id)).json()
    provider = me.get("provider")
    if provider is None:
        _register_provider(test_client, telegram_id, [service], [commune])
        return
    services = list(dict.fromkeys([*provider["services"], service]))
    communes = list(dict.fromkeys([*provider["communes"], commune]))
    for added in (key for key in services if key not in provider["services"]):
        # Un vérifié n'ajoute pas un service lui-même : demande, puis
        # approbation de l'équipe par la règle du backend.
        asked = test_client.post(
            "/api/me/provider-profile/service-additions", json={"service_key": added}, headers=_as(telegram_id)
        )
        assert asked.status_code == 200, asked.json()
        from backend.app import profils

        with importlib.import_module("backend.app.database").SessionLocal() as db:
            profils.decide_service_addition(db, asked.json()["service_addition"]["id"], True, None)
            db.commit()
    if communes != provider["communes"]:
        assert test_client.put("/api/me/provider-profile/communes", json={"communes": communes}, headers=_as(telegram_id)).status_code == 200


def _setup_mission_with_quote(test_client, amount=100.0, currency="USD", urgent=False):
    _register_client(test_client, 42)
    mission_id = _create_mission(test_client, alert=(7, 8), currency=currency, urgent=urgent)
    quote_response = test_client.post(
        "/api/bot/quotes",
        json={
            "mission_id": mission_id,
            "lines": [{"description": "Travail complet", "unit_price": amount}],
            "currency": currency,
            "delay_hours": 2,
        },
        headers=_as(7),
    )
    assert quote_response.status_code == 200
    return mission_id, quote_response.json()["quote"]["id"]


def test_accepting_a_quote_rejects_the_others_and_confirms_mission(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client)
        _register_provider(test_client, 8, ["service_nettoyage"], ["Gombe"])
        second_quote = test_client.post(
            "/api/bot/quotes",
            json={"mission_id": mission_id, "lines": [{"description": "Travail complet", "unit_price": 90.0}], "currency": "USD", "delay_hours": 3},
            headers=_as(8),
        ).json()["quote"]

        accept_response = test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))
        assert accept_response.status_code == 200
        assert accept_response.json()["quote"]["status"] == "accepted"

        mission = test_client.get(f"/api/bot/missions/{mission_id}", headers=_as(42)).json()["mission"]
        assert mission["status"] == "confirmed"
        assert mission["provider_telegram_id"] == 7

        second_quote_after = test_client.post(f"/api/bot/quotes/{second_quote['id']}/reject", headers=_as(42))
        assert second_quote_after.json()["quote"]["status"] == "rejected"


def test_payment_amounts_use_urgent_commission_rate():
    from decimal import Decimal

    from backend.app.ledger import payment_amounts

    normal = payment_amounts(100.0, urgent=False)
    assert normal == {"total": Decimal("100.00"), "commission": Decimal("10.00"), "net": Decimal("90.00")}

    urgent = payment_amounts(100.0, urgent=True)
    assert urgent["commission"] == Decimal("15.00")
    assert urgent["net"] == Decimal("85.00")


def test_client_pays_exactly_the_quote_amount_in_both_currencies():
    """Frais Tola supprimés : le total client == le montant du devis, USD comme CDF."""
    from decimal import Decimal

    from backend.app.ledger import payment_amounts

    assert payment_amounts(100.0, urgent=False)["total"] == Decimal("100.00")
    assert payment_amounts(250000.0, urgent=False)["total"] == Decimal("250000.00")


def test_mission_cannot_start_before_escrow_payment(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))

        for path, actor in (("presence/arrived", 7), ("presence/confirm", 42)):
            response = test_client.post(f"/api/bot/missions/{mission_id}/{path}", headers=_as(actor))
            assert response.status_code == 409
            assert response.json()["detail"]["code"] == "not_paid"
            assert response.json()["detail"]["mission"]["status"] == "confirmed"
        # Plus de route « démarrer » : la mission démarre à l'arrivée confirmée.
        assert test_client.post(f"/api/bot/missions/{mission_id}/start", headers=_as(7)).status_code == 404


def test_full_escrow_and_release_flow(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))

        pay_response = _fund(test_client, mission_id=mission_id, quote_id=quote_id)
        assert pay_response.status_code == 200
        assert pay_response.json()["intent"]["status"] == "succeeded"
        assert pay_response.json()["money"]["funding"]["reference"] == "SIM-PAY-000001"
        assert pay_response.json()["money"]["funding"]["net"] == "90.00"

        start_response = test_client.post(f"/api/bot/missions/{mission_id}/presence/confirm", headers=_as(42))
        assert start_response.status_code == 200
        assert start_response.json()["mission"]["status"] == "in_progress"

        finish_response = test_client.post(f"/api/bot/missions/{mission_id}/finish", headers=_as(7))
        assert finish_response.status_code == 200
        assert finish_response.json()["mission"]["status"] == "awaiting_confirmation"

        release_response = test_client.post(f"/api/bot/missions/{mission_id}/confirm", headers=_as(42))
        assert release_response.status_code == 200
        released = release_response.json()["mission"]
        assert released["status"] == "completed"
        assert released["payment_status"] == "released"

        assert _me(test_client, 7)["provider"]["wallet_balance_usd"] == 90.0
        assert test_client.get("/api/me/wallet", headers=_as(7)).json()["wallet"]["wallet_balance_usd"] == 90.0


def test_wallet_shows_secured_money_and_history_from_the_ledger(tmp_path, monkeypatch, backend_db_url):
    """Argent sécurisé = net des missions payées, pas encore réglées, sans
    litige ; l'historique lit les écritures du portefeuille."""
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    def wallet(telegram_id):
        return test_client.get("/api/me/wallet", headers=_as(telegram_id)).json()["wallet"]

    def history(telegram_id, limit=20):
        response = test_client.get(f"/api/me/wallet/history?limit={limit}", headers=_as(telegram_id))
        assert response.status_code == 200
        return response.json()["entries"]

    with _authed_client(backend_main) as test_client:
        assert (wallet(7)["secured_usd"], wallet(7)["secured_cdf"]) == (0.0, 0.0)
        assert history(7) == []

        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))
        _fund(test_client, mission_id=mission_id, quote_id=quote_id)
        assert (wallet(7)["secured_usd"], wallet(7)["wallet_balance_usd"]) == (90.0, 0.0)
        assert wallet(42)["secured_usd"] == 0.0, "le client n'a rien de sécurisé à recevoir"

        test_client.post(f"/api/bot/missions/{mission_id}/presence/confirm", headers=_as(42))
        test_client.post(f"/api/bot/missions/{mission_id}/finish", headers=_as(7))
        test_client.post(f"/api/bot/missions/{mission_id}/confirm", headers=_as(42))
        assert (wallet(7)["secured_usd"], wallet(7)["wallet_balance_usd"]) == (0.0, 90.0)

        entries = history(7)
        assert [(entry["kind"], entry["mission_id"], entry["currency"], entry["amount"]) for entry in entries] == [
            ("release", mission_id, "USD", "90.00")
        ]
        assert entries[0]["created_at"]
        assert history(7, limit=0) == entries, "limite ramenée entre 1 et 50"

        # Une mission en litige n'est plus comptée comme sécurisée.
        second_id, second_quote = _setup_mission_with_quote(test_client, amount=50.0)
        test_client.post(f"/api/bot/quotes/{second_quote}/accept", headers=_as(42))
        _fund(test_client, mission_id=second_id, quote_id=second_quote)
        assert wallet(7)["secured_usd"] == 45.0
        test_client.post(f"/api/bot/missions/{second_id}/dispute", json={"reason": "Travail non fait"}, headers=_as(42))
        assert wallet(7)["secured_usd"] == 0.0


def test_wallet_payment_fails_when_balance_insufficient(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))

        response = _fund(test_client, mission_id=mission_id, quote_id=quote_id, method="wallet")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "insufficient_balance"
        assert response.json()["detail"]["mission"]["payment_status"] is None


def test_wallet_payment_succeeds_and_debits_balance(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))
        _credit_client_wallet(database_module, 42, 200.0)

        response = _fund(test_client, mission_id=mission_id, quote_id=quote_id, method="wallet")
        assert response.status_code == 200
        assert response.json()["money"]["funding"]["reference"] == f"WLT-{quote_id:04d}"

        profile = _me(test_client, 42)
        assert profile["client"]["wallet_balance_usd"] == 100.0  # 200 - 100 (devis seul, plus de frais Tola)


def test_money_endpoints_return_a_stable_code_and_the_current_mission_on_refusal(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        _fund(test_client, mission_id=mission_id, quote_id=quote_id)

        second = _fund(test_client, mission_id=mission_id, quote_id=quote_id + 1)
        assert second.status_code == 409
        assert second.json()["detail"]["code"] == "already_paid"
        assert second.json()["detail"]["money"]["funding"]["total"] == "100.00"

        intruder = test_client.post(f"/api/bot/missions/{mission_id}/confirm", headers=_as(999))
        assert intruder.status_code == 403
        assert intruder.json()["detail"]["code"] == "not_mission_client"

        missing = test_client.post("/api/bot/missions/4242/confirm", headers=_as(42))
        assert missing.status_code == 404
        assert missing.json()["detail"] == {"code": "mission_not_found"}


def test_dispute_decision_waits_can_be_contested_and_is_reviewed_by_someone_else(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _grant_admin(database_module, 1)

    sent = []
    boite_envoi.record_telegram(monkeypatch, lambda telegram_id, text, markup: sent.append((telegram_id, markup)))

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        _fund(test_client, mission_id=mission_id, quote_id=quote_id)

        dispute = test_client.post(f"/api/bot/missions/{mission_id}/dispute", json={"reason": "Travail non fait"}, headers=_as(42))
        assert dispute.status_code == 200
        assert dispute.json()["mission"]["status"] == "disputed"
        assert dispute.json()["mission"]["dispute_deadline"] is not None

        frozen = test_client.post(f"/api/bot/missions/{mission_id}/confirm", headers=_as(42))
        assert frozen.status_code == 409
        assert frozen.json()["detail"]["code"] == "mission_disputed"

        not_admin = test_client.post(
            f"/api/bot/missions/{mission_id}/dispute/decide",
            json={"decision": "refund"},
            headers=_as(42),
        )
        assert not_admin.status_code == 403
        assert not_admin.json()["detail"] == {"code": "not_admin"}

        # Première décision : enregistrée, l'argent ne bouge pas avant 3 jours.
        sent.clear()
        decided = test_client.post(
            f"/api/bot/missions/{mission_id}/dispute/decide",
            json={"decision": "release"},
            headers=_as(1),
        )
        assert decided.status_code == 200
        assert decided.json()["mission"]["status"] == "disputed"
        assert decided.json()["money"]["settlement"] is None
        decision = decided.json()["money"]["dispute_decisions"][0]
        assert (decision["round"], decision["state"], decision["provider_amount"]) == (1, "pending", "90.00")
        assert "decided_by_telegram_id" not in decision
        assert test_client.get("/api/me/wallet", headers=_as(7)).json()["wallet"]["wallet_balance_usd"] == 0.0
        assert sorted(telegram_id for telegram_id, _ in sent) == [7, 42]
        assert all("Contester" in str(markup) for _, markup in sent)

        stranger = test_client.post(f"/api/bot/missions/{mission_id}/dispute/contest", json={"reason": "Moi aussi"}, headers=_as(999))
        assert stranger.status_code == 403
        assert stranger.json()["detail"]["code"] == "not_mission_party"

        sent.clear()
        contested = test_client.post(
            f"/api/bot/missions/{mission_id}/dispute/contest", json={"reason": "Le travail n'est pas fini"}, headers=_as(42)
        )
        assert contested.status_code == 200
        assert contested.json()["money"]["dispute_decisions"][0]["state"] == "contested"
        # Le prestataire et l'admin sont prévenus.
        assert sorted(telegram_id for telegram_id, _ in sent) == [1, 7]

        listed = test_client.get("/api/admin/missions?status=disputed", headers=_as(1)).json()["missions"][0]
        assert listed["dispute_decisions"][0]["decided_by_telegram_id"] == 1
        assert listed["dispute_decisions"][0]["contest_reason"] == "Le travail n'est pas fini"

        same_person = test_client.post(
            f"/api/bot/missions/{mission_id}/dispute/decide",
            json={"decision": "split", "provider_percentage": 50},
            headers=_as(1),
        )
        assert same_person.status_code == 403
        assert same_person.json()["detail"]["code"] == "same_reviewer"

        # Une autre personne de Nexis Hub revoit : décision finale, exécutée tout de suite.
        _grant_admin(database_module, 2)
        sent.clear()
        reviewed = test_client.post(
            f"/api/bot/missions/{mission_id}/dispute/decide",
            json={"decision": "split", "provider_percentage": 50},
            headers=_as(2),
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["mission"]["payment_status"] == "split"
        assert reviewed.json()["money"]["settlement"]["provider_amount"] == "45.00"
        assert reviewed.json()["money"]["settlement"]["client_amount"] == "50.00"
        assert reviewed.json()["money"]["settlement"]["platform_amount"] == "5.00"
        assert test_client.get("/api/me/wallet", headers=_as(7)).json()["wallet"]["wallet_balance_usd"] == 45.0
        assert test_client.get("/api/me/wallet", headers=_as(42)).json()["wallet"]["wallet_balance_usd"] == 50.0
        assert sorted(telegram_id for telegram_id, _ in sent) == [7, 42]

        again = test_client.post(
            f"/api/bot/missions/{mission_id}/dispute/decide",
            json={"decision": "refund"},
            headers=_as(2),
        )
        assert again.status_code == 409
        assert again.json()["detail"]["code"] == "already_settled"

        gone = test_client.post(f"/api/bot/missions/{mission_id}/dispute/resolve", json={"decision": "refund"}, headers=_as(2))
        assert gone.status_code in (404, 405)


def test_profile_provider_missions_are_filtered_by_provider_not_client(tmp_path, monkeypatch, backend_db_url):
    """Régression backend-parity-auditor : provider_missions réutilisait le
    même filtre que client_missions (BotMission.telegram_id) au lieu de
    filtrer sur provider_telegram_id — un prestataire ne voyait jamais ses
    missions assignées (ou, pire, celles d'un client au même telegram_id)."""
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))

        assert len(_my_missions(test_client, 42, "client")) == 1
        provider_missions = _my_missions(test_client, 7, "provider")
        assert len(provider_missions) == 1
        assert provider_missions[0]["mission_id"] == mission_id
        assert provider_missions[0]["client_name"] == "Client"
        assert _my_missions(test_client, 7, "client") == [], "7 n'est pas client de cette mission"


def test_three_declined_alerts_in_a_row_pause_the_provider(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_provider(test_client, 9, ["service_nettoyage"], ["Gombe"])
        missions = [_create_mission(test_client, alert=(9,)) for _ in range(3)]

        for mission_id in missions[:2]:
            response = test_client.post(f"/api/bot/missions/{mission_id}/decline", headers=_as(9))
            assert response.json()["provider"]["status"] == "available"

        third_response = test_client.post(f"/api/bot/missions/{missions[2]}/decline", headers=_as(9))
        assert third_response.json()["provider"]["status"] == "paused"
        assert third_response.json()["provider"]["consecutive_ignored"] == 3

        # Se remettre disponible remet le compteur à zéro.
        back = test_client.patch("/api/me/provider-profile/status", json={"status": "available"}, headers=_as(9))
        assert back.json()["provider"]["consecutive_ignored"] == 0


def test_update_my_language(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_client(test_client, 1, "Alice")

        response = test_client.patch("/api/me/language", json={"language": "en"}, headers=_as(1))
        assert response.status_code == 200
        assert response.json()["client"]["language"] == "en"

        unknown = test_client.patch("/api/me/language", json={"language": "en"}, headers=_as(999))
        assert unknown.status_code == 404


def _complete_mission_flow(test_client, amount=100.0, currency="USD", provider_telegram_id=7):
    mission_id, quote_id = _setup_mission_with_quote(test_client, amount=amount, currency=currency)
    test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))
    assert _fund(test_client, mission_id=mission_id, quote_id=quote_id).status_code == 200
    test_client.post(f"/api/bot/missions/{mission_id}/presence/confirm", headers=_as(42))
    test_client.post(f"/api/bot/missions/{mission_id}/finish", headers=_as(provider_telegram_id))
    release_response = test_client.post(f"/api/bot/missions/{mission_id}/confirm", headers=_as(42))
    assert release_response.status_code == 200
    return mission_id


def test_review_creation_updates_provider_average_and_total_reviews(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id = _complete_mission_flow(test_client)
        first = test_client.post(
            "/api/bot/reviews",
            json={"mission_id": mission_id, "rating": 5, "comment": "Top"},
            headers=_as(42),
        )
        assert first.status_code == 200
        assert first.json()["review"]["rating"] == 5

        second_mission_id = _complete_mission_flow(test_client)
        second = test_client.post(
            "/api/bot/reviews",
            json={"mission_id": second_mission_id, "rating": 3},
            headers=_as(42),
        )
        assert second.status_code == 200

        provider_profile = _me(test_client, 7)
        assert provider_profile["provider"]["average_rating"] == 4.0
        assert provider_profile["provider"]["total_reviews"] == 2


def test_review_rejected_for_duplicate_mission(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id = _complete_mission_flow(test_client)
        test_client.post("/api/bot/reviews", json={"mission_id": mission_id, "rating": 4}, headers=_as(42))

        duplicate = test_client.post(
            "/api/bot/reviews",
            json={"mission_id": mission_id, "rating": 2},
            headers=_as(42),
        )
        assert duplicate.status_code == 400
        assert "déjà été évaluée" in duplicate.json()["detail"]


def test_review_rejected_for_rating_out_of_range(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id = _complete_mission_flow(test_client)

        too_low = test_client.post("/api/bot/reviews", json={"mission_id": mission_id, "rating": 0}, headers=_as(42))
        assert too_low.status_code == 400
        assert "1 et 5" in too_low.json()["detail"]

        too_high = test_client.post("/api/bot/reviews", json={"mission_id": mission_id, "rating": 6}, headers=_as(42))
        assert too_high.status_code == 400
        assert "1 et 5" in too_high.json()["detail"]


def test_review_rejected_for_mismatched_client(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id = _complete_mission_flow(test_client)

        response = test_client.post(
            "/api/bot/reviews",
            json={"mission_id": mission_id, "rating": 5},
            headers=_as(999),
        )
        assert response.status_code == 400
        assert "associé" in response.json()["detail"]


def test_a_provider_language_is_the_language_of_the_account(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"])

        response = test_client.patch("/api/me/language", json={"language": "ln"}, headers=_as(1))
        assert response.status_code == 200
        assert response.json()["provider"]["language"] == "ln"
        assert test_client.get("/api/bot/telegram/1/language").json() == {"status": "ok", "language": "ln"}
        # Personne inconnue : le bot lui écrit en français.
        assert test_client.get("/api/bot/telegram/999/language").json()["language"] is None


# ── Statistiques prestataire et badges (Phase 1) ────────────────


def _rate(test_client, mission_id, rating, client_telegram_id=42):
    return test_client.post(
        "/api/bot/reviews",
        json={"mission_id": mission_id, "rating": rating},
        headers=_as(client_telegram_id),
    )


def _provider_stats(test_client, provider_telegram_id=7):
    return _me(test_client, provider_telegram_id)["provider"]


def test_completing_a_mission_counts_towards_total_missions(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _complete_mission_flow(test_client)
        assert _provider_stats(test_client)["total_missions"] == 1

        _complete_mission_flow(test_client)
        assert _provider_stats(test_client)["total_missions"] == 2


def test_success_rate_is_100_when_nothing_has_failed(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _complete_mission_flow(test_client)
        assert _provider_stats(test_client)["success_rate"] == 100.0


def test_a_disputed_mission_lowers_the_success_rate(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _complete_mission_flow(test_client)
        _complete_mission_flow(test_client)
        disputed_id = _complete_mission_flow(test_client)

        # Une des trois part en litige, puis on redéclenche un recalcul.
        from backend.app import crud
        from backend.app.models import BotMission

        with database_module.SessionLocal() as db:
            db.get(BotMission, disputed_id).status = "disputed"
            db.commit()
            from backend.app import ledger

            crud._recompute_provider_stats(db, ledger.account_id_for(db, ledger.TELEGRAM, 7))

        stats = _provider_stats(test_client)
        assert stats["total_missions"] == 2
        assert stats["success_rate"] == round(2 / 3 * 100, 2)


def test_provider_earns_premium_badge_at_five_missions_and_good_rating(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        for index in range(5):
            mission_id = _complete_mission_flow(test_client)
            _rate(test_client, mission_id, 5)

        stats = _provider_stats(test_client)
        assert stats["total_missions"] == 5
        assert stats["average_rating"] == 5.0
        assert stats["badge"] == "premium"


def test_badge_stays_below_premium_when_rating_is_too_low(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        for index in range(5):
            mission_id = _complete_mission_flow(test_client)
            _rate(test_client, mission_id, 3)  # moyenne 3.0 < 4.0

        stats = _provider_stats(test_client)
        assert stats["total_missions"] == 5
        # Prestataire vérifié (sinon il n'aurait eu aucune mission) : badge de base.
        assert stats["badge"] == "verified"


def test_badge_falls_back_to_verified_when_no_tier_is_earned(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_provider(test_client, 7, ["service_plomberie"], ["Gombe"])

        mission_id = _complete_mission_flow(test_client)
        _rate(test_client, mission_id, 5)

        stats = _provider_stats(test_client)
        assert stats["total_missions"] == 1  # trop peu pour premium
        assert stats["badge"] == "verified"


def test_a_new_provider_has_no_badge_tier(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        _register_provider(test_client, 7, ["service_plomberie"], ["Gombe"], verified=False)
        stats = _provider_stats(test_client)
        assert stats["badge"] == "pending"
        assert stats["total_missions"] == 0


# ── Authentification backend (X-API-Key) ────────────────────────


def test_request_without_api_key_is_rejected(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with TestClient(backend_main.app) as test_client:
        response = test_client.get("/api/me/profile", headers=_as(12345))
        assert response.status_code == 401


def test_request_with_wrong_api_key_is_rejected(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with TestClient(backend_main.app) as test_client:
        response = test_client.get("/api/me/profile", headers={"X-API-Key": "guessed-wrong-key", **_as(12345)})
        assert response.status_code == 401


def test_request_with_correct_api_key_is_accepted(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        response = test_client.get("/api/me/profile", headers=_as(12345))
        assert response.status_code == 200


def test_health_endpoint_needs_no_api_key(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with TestClient(backend_main.app) as test_client:
        response = test_client.get("/health")
        assert response.status_code == 200


# ── Vérification / suspension prestataire ───────────────────────


def test_verify_provider_endpoint_sets_is_verified(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _grant_admin(database_module, TEST_ADMIN)

    with _authed_client(backend_main) as test_client:
        pending = _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"], verified=False)
        assert pending["is_verified"] is False

        refused = test_client.post(f"/api/admin/providers/{pending['account_id']}/verify", headers=_as(TEST_ADMIN))
        assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "identity_not_verified")
        with database_module.SessionLocal() as db:
            profils_de_test.identite_acceptee(db, pending["account_id"])
            db.commit()

        response = test_client.post(f"/api/admin/providers/{pending['account_id']}/verify", headers=_as(TEST_ADMIN))
        assert response.status_code == 200
        assert response.json()["provider"]["is_verified"] is True
        assert response.json()["provider"]["status"] == "available"


def test_suspend_then_unsuspend_provider(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _grant_admin(database_module, TEST_ADMIN)

    with _authed_client(backend_main) as test_client:
        account_id = _register_provider(test_client, 1, ["service_nettoyage"], ["Gombe"])["account_id"]

        suspend_response = test_client.post(f"/api/admin/providers/{account_id}/suspend", headers=_as(TEST_ADMIN))
        assert suspend_response.status_code == 200
        assert suspend_response.json()["provider"]["is_suspended"] is True
        # La suspension est un drapeau : le statut est retrouvé au rétablissement.
        assert suspend_response.json()["provider"]["status"] == "available"

        unsuspend_response = test_client.post(f"/api/admin/providers/{account_id}/unsuspend", headers=_as(TEST_ADMIN))
        assert unsuspend_response.status_code == 200
        assert unsuspend_response.json()["provider"]["is_suspended"] is False
        assert unsuspend_response.json()["provider"]["status"] == "available"


def test_verify_unknown_provider_returns_404(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _grant_admin(database_module, TEST_ADMIN)

    with _authed_client(backend_main) as test_client:
        response = test_client.post("/api/admin/providers/999999/verify", headers=_as(TEST_ADMIN))
        assert response.status_code == 404


def test_the_old_profile_routes_by_telegram_id_are_gone(tmp_path, monkeypatch, backend_db_url):
    """Le bot et la Mini App passent par les routes au nom de l'acteur : les
    routes qui prenaient l'identifiant Telegram de n'importe qui n'existent
    plus."""
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        for method, path in (
            ("post", "/api/bot/users"),
            ("post", "/api/bot/providers"),
            ("patch", "/api/bot/users/1/language"),
            ("patch", "/api/bot/users/1/name"),
            ("patch", "/api/bot/providers/1/language"),
            ("patch", "/api/bot/providers/1/services"),
            ("patch", "/api/bot/providers/1/status"),
            ("post", "/api/bot/providers/1/verify"),
            ("post", "/api/bot/providers/1/suspend"),
            ("post", "/api/bot/providers/1/unsuspend"),
            ("post", "/api/bot/providers/1/ignored"),
            ("post", "/api/bot/providers/1/ignored/reset"),
            ("get", "/api/bot/providers/matching"),
            ("post", "/api/bot/providers/rank"),
            ("get", "/api/bot/service-requests/pending"),
            ("get", "/api/bot/service-requests/1"),
            ("patch", "/api/bot/service-requests/1/status"),
            ("get", "/api/profile/1"),
        ):
            assert getattr(test_client, method)(path).status_code in (404, 405), path


def test_a_payment_never_creates_a_mission(tmp_path, monkeypatch, backend_db_url):
    """Payer une mission que le backend ne connaît pas : refus propre, rien
    n'est créé (avant, la demande de paiement créait la mission)."""
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _credit_client_wallet(database_module, 42, 500.0)

    with _authed_client(backend_main) as test_client:
        wallet = test_client.post("/api/bot/missions/555/fund", json={"method": "wallet", "quote_id": 1}, headers=_as(42))
        intent = test_client.post(
            "/api/bot/missions/555/payment-intents",
            json={"quote_id": 1, "phone": "+243810000000", "operator": "mpesa"},
            headers=_as(42),
        )

        assert wallet.status_code == intent.status_code == 404
        assert wallet.json()["detail"] == intent.json()["detail"] == {"code": "mission_not_found"}
        assert test_client.get("/api/bot/missions/555", headers=_as(42)).status_code == 404


def test_the_channel_cannot_choose_the_amount_or_the_provider(tmp_path, monkeypatch, backend_db_url):
    """Les anciens champs (montant, prestataire, devis du bot) sont ignorés :
    le montant payé est celui du devis accepté."""
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _credit_client_wallet(database_module, 42, 500.0)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=80.0)
        test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42))
        response = test_client.post(
            f"/api/bot/missions/{mission_id}/fund",
            json={"method": "wallet", "quote_id": quote_id, "amount": 1.0, "provider_telegram_id": 42, "quote_ref": 99},
            headers=_as(42),
        )

        assert response.status_code == 200
        assert response.json()["money"]["funding"]["total"] == "80.00"
        assert response.json()["mission"]["provider_telegram_id"] == 7


def test_a_quote_must_be_accepted_before_payment(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _credit_client_wallet(database_module, 42, 500.0)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client)
        response = test_client.post(
            f"/api/bot/missions/{mission_id}/fund", json={"method": "wallet", "quote_id": quote_id}, headers=_as(42)
        )
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "quote_not_accepted"


def test_only_one_quote_is_accepted_and_it_cannot_be_withdrawn(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, first = _setup_mission_with_quote(test_client)
        _register_provider(test_client, 8, ["service_nettoyage"], ["Gombe"])
        second = test_client.post(
            "/api/bot/quotes",
            json={"mission_id": mission_id, "lines": [{"description": "Travail complet", "unit_price": 90.0}], "currency": "USD", "delay_hours": 3},
            headers=_as(8),
        ).json()["quote"]["id"]

        assert test_client.post(f"/api/bot/quotes/{first}/accept", headers=_as(42)).status_code == 200
        assert test_client.post(f"/api/bot/quotes/{first}/accept", headers=_as(42)).status_code == 200, "rejeu"
        assert test_client.post(f"/api/bot/quotes/{second}/accept", headers=_as(42)).json()["detail"] == {"code": "quote_not_open"}
        assert test_client.post(f"/api/bot/quotes/{first}/reject", headers=_as(42)).json()["detail"] == {"code": "quote_not_open"}
        late = test_client.post(
            "/api/bot/quotes",
            json={"mission_id": mission_id, "lines": [{"description": "Travail complet", "unit_price": 70.0}], "currency": "USD", "delay_hours": 1},
            headers=_as(8),
        )
        assert late.json()["detail"] == {"code": "mission_not_open"}


def test_backend_refuses_a_quote_from_the_mission_client(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, _ = _setup_mission_with_quote(test_client)
        _register_provider(test_client, 42, ["service_nettoyage"], ["Gombe"])
        response = test_client.post(
            "/api/bot/quotes",
            json={"mission_id": mission_id, "lines": [{"description": "Travail complet", "unit_price": 10.0}], "currency": "USD", "delay_hours": 1},
            headers=_as(42),
        )

        assert response.status_code == 409
        assert response.json()["detail"] == {"code": "provider_is_client"}


@pytest.mark.parametrize(
    "change",
    [
        {"lines": [{"description": "Travail complet", "unit_price": 0}]},
        {"lines": [{"description": "Travail complet", "unit_price": -50.0}]},
        {"lines": [{"description": "Travail complet", "unit_price": "NaN"}]},
        {"lines": [{"description": "Travail complet", "unit_price": "Infinity"}]},
        {"lines": [{"description": "Travail complet", "unit_price": "10.005"}]},
        {"lines": [{"description": "Travail complet", "unit_price": 10, "quantity": 0}]},
        {"lines": [{"description": "ok", "unit_price": 10}]},
        {"lines": []},
        {"lines": [{"description": "Travail complet", "unit_price": 1}] * 31},
        {"amount": 80.0},
        {"lines": [{"description": "Travail complet", "unit_price": 10, "line_total": 1}]},
        {"currency": "EUR"},
        {"delay_hours": 0},
        {"delay_hours": -3},
        {"message": "x" * 4097},
    ],
)
def test_a_quote_with_an_impossible_amount_currency_delay_or_message_is_refused(
    tmp_path, monkeypatch, backend_db_url, change
):
    """Le backend ne compte pas sur le bot pour filtrer : un devis vide, négatif,
    infini, dans une autre devise ou sans délai n'est jamais enregistré."""
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id, _ = _setup_mission_with_quote(test_client)
        body = {"mission_id": mission_id, "lines": [{"description": "Travail complet", "unit_price": 80.0}], "currency": "USD", "delay_hours": 1, "message": "ok", **change}
        response = test_client.post("/api/bot/quotes", json=body, headers=_as(8))

        assert response.status_code == 422
    with database_module.SessionLocal() as db:
        assert db.query(backend_main.BotQuote).count() == 1  # seul le devis du départ


def test_mobile_money_cannot_be_declared_paid_by_the_bot(tmp_path, monkeypatch, backend_db_url):
    """Seul l'agrégateur confirme un paiement Mobile Money : /fund le refuse."""
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        response = test_client.post(
            "/api/bot/missions/1/fund",
            json={"method": "mobile_money", "quote_id": 1},
            headers=_as(42),
        )
        assert response.status_code == 400
        assert response.json()["detail"] == {"code": "use_payment_intent"}


def test_payout_endpoints_hold_then_pay_after_admin_approval(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _grant_admin(database_module, 1)

    with _authed_client(backend_main) as test_client:
        _complete_mission_flow(test_client)  # le prestataire 7 gagne 90 USD
        number = {"phone": "+243970000000", "operator": "airtel"}
        added = test_client.post("/api/bot/payout-destinations", json=number, headers=_as(7)).json()["destination"]
        assert (added["status"], added["usable_after"]) == ("active", None), "premier numéro : utilisable tout de suite"
        again = test_client.post("/api/bot/payout-destinations", json=number, headers=_as(7)).json()["destination"]
        assert again["id"] == added["id"], "double envoi : le même numéro"
        other = test_client.post(
            "/api/bot/payout-destinations", json={"phone": "+243970000009", "operator": "airtel"}, headers=_as(7)
        )
        assert (other.status_code, other.json()["detail"]) == (403, {"code": "destination_change_in_app"})
        assert [d["id"] for d in test_client.get("/api/bot/payout-destinations", headers=_as(7)).json()["destinations"]] == [added["id"]]
        payout = {"amount": 50.0, "currency": "USD", "destination_id": added["id"]}

        requested = test_client.post("/api/bot/payouts", json=payout, headers=_as(7)).json()["payout"]
        assert requested["status"] == "awaiting_approval"
        assert test_client.get("/api/me/wallet", headers=_as(7)).json()["wallet"]["wallet_balance_usd"] == 40.0
        assert test_client.get("/api/bot/payouts", headers=_as(7)).status_code == 403, "liste réservée à l'admin"
        assert [p["id"] for p in test_client.get("/api/bot/payouts", headers=_as(1)).json()["payouts"]] == [requested["id"]]

        for decision in ("approve", "reject"):
            refused = test_client.post(f"/api/bot/payouts/{requested['id']}/{decision}", json={}, headers=_as(7))
            assert refused.status_code == 403
            assert refused.json()["detail"] == {"code": "not_admin"}

        approved = test_client.post(f"/api/bot/payouts/{requested['id']}/approve", json={}, headers=_as(1))
        assert approved.json()["payout"]["status"] == "succeeded"
        assert (approved.json()["payout"]["phone"], approved.json()["payout"]["destination_id"]) == ("+243970000000", added["id"])

        stranger = test_client.post("/api/bot/payouts", json={**payout, "amount": 5.0}, headers=_as(42))
        assert stranger.json()["detail"] == {"code": "destination_not_found"}, "le numéro d'un autre compte n'existe pas pour lui"

        too_much = test_client.post("/api/bot/payouts", json={**payout, "amount": 100.0}, headers=_as(7))
        assert too_much.status_code == 409
        assert too_much.json()["detail"] == {"code": "insufficient_balance"}


def test_webhook_without_a_valid_signature_is_refused(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        response = test_client.post("/api/payments/webhook/simulation", content=b'{"reference": "SIM-PAY-000001"}')
        assert response.status_code == 401
        assert test_client.post("/api/payments/webhook/flexpay", content=b"{}").status_code == 404


def test_an_oversized_payment_webhook_is_refused_before_its_signature(tmp_path, monkeypatch, backend_db_url):
    """Un corps énorme n'est jamais lu en entier : 413 avant la signature."""
    from backend.app import payment_gateway
    from backend.app.payment_gateway import SimulationGateway

    read = []

    class CountingGateway(SimulationGateway):
        name = "signed"

        def verify_webhook(self, headers, body):
            read.append(len(body))
            return super().verify_webhook(headers, body)

    monkeypatch.setitem(payment_gateway.GATEWAYS, "signed", CountingGateway)
    monkeypatch.setenv("PAYMENT_GATEWAY", "signed")
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        limit = backend_main.MAX_PAYMENT_WEBHOOK_BYTES
        assert test_client.post("/api/payments/webhook/signed", content=b"x" * (limit + 1)).status_code == 413
        assert read == []
        assert test_client.post("/api/payments/webhook/signed", content=b"x" * limit).status_code == 401
        assert read == [limit]


def test_a_signed_webhook_finds_the_intent_by_our_reference(tmp_path, monkeypatch, backend_db_url):
    """Le webhook désigne l'intention par notre référence, connue dès la
    demande ; il ne fait jamais foi seul : le statut est relu chez l'agrégateur."""
    import json

    from backend.app import payment_gateway
    from backend.app.payment_gateway import PENDING, GatewayResult, InvalidWebhook, SimulationGateway, WebhookNotice

    confirmed = set()

    class SignedGateway(SimulationGateway):
        name = "signed"

        def request_collection(self, intent):
            return GatewayResult(PENDING)

        def collection_status(self, intent):
            return super().collection_status(intent) if intent.reference in confirmed else GatewayResult(PENDING)

        def verify_webhook(self, headers, body):
            if headers.get("x-test-signature") != "ok":
                raise InvalidWebhook("signature absente")
            return WebhookNotice(reference=json.loads(body)["reference"])

    monkeypatch.setitem(payment_gateway.GATEWAYS, "signed", SignedGateway)
    monkeypatch.setenv("PAYMENT_GATEWAY", "signed")
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    boite_envoi.record_telegram(monkeypatch)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client)
        intent = _fund(test_client, mission_id=mission_id, quote_id=quote_id).json()["intent"]
        assert intent["status"] == "pending" and intent["reference"].startswith("NXI")

        def webhook(reference, signature="ok"):
            return test_client.post(
                "/api/payments/webhook/signed",
                content=json.dumps({"reference": reference}).encode(),
                headers={"X-Test-Signature": signature},
            )

        assert webhook(intent["reference"], signature="faux").status_code == 401
        assert webhook("NXI" + "0" * 32).json() == {"status": "ignored"}
        # Webhook reçu, mais l'agrégateur ne confirme pas encore : rien ne bouge.
        assert webhook(intent["reference"]).json() == {"status": "ok"}
        assert test_client.get(f"/api/bot/missions/{mission_id}", headers=_as(42)).json()["mission"]["payment_status"] in (None, "unpaid")

        confirmed.add(intent["reference"])
        assert webhook(intent["reference"]).json() == {"status": "ok"}
        assert test_client.get(f"/api/bot/missions/{mission_id}", headers=_as(42)).json()["mission"]["payment_status"] == "paid_escrow"


def test_payment_intents_name_the_parties_by_account(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    from backend.app import ledger
    from backend.app.models import PaymentIntent

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client)
        assert _fund(test_client, mission_id=mission_id, quote_id=quote_id).status_code == 200
    with database_module.SessionLocal() as db:
        request = db.query(PaymentIntent).one().funding_request
        assert request["quote_id"] == quote_id
        assert "amount" not in request, "le montant est relu dans le devis, jamais gardé de la demande"
        assert request["client_account_id"] == ledger.account_id_for(db, ledger.TELEGRAM, 42)
        assert request["provider_account_id"] == ledger.account_id_for(db, ledger.TELEGRAM, 7)
        assert "client_telegram_id" not in request and "provider_telegram_id" not in request


# ── Acteur : identité de canal résolue par le backend ───────────


def test_actions_without_a_valid_actor_are_refused(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        missing = test_client.post("/api/bot/missions/1/confirm")
        assert missing.status_code == 400
        assert missing.json()["detail"] == {"code": "actor_required"}
        unknown = test_client.post(
            "/api/bot/missions/1/confirm", headers={"X-Actor-Channel": "sms", "X-Actor-Id": "42"}
        )
        assert unknown.json()["detail"] == {"code": "unknown_channel"}
        # L'acteur `app` ne naît que d'une session vérifiée par l'API publique :
        # l'API des canaux de confiance ne l'accepte jamais par en-têtes.
        as_app = test_client.post(
            "/api/bot/missions/1/confirm", headers={"X-Actor-Channel": "app", "X-Actor-Id": "x" * 32}
        )
        assert as_app.status_code == 400
        assert as_app.json()["detail"] == {"code": "unknown_channel"}
        forged = test_client.post("/api/bot/missions/1/confirm", headers={"X-Actor-Channel": "telegram", "X-Actor-Id": "42 OR 1"})
        assert forged.json()["detail"] == {"code": "invalid_actor"}


def test_only_the_mission_client_accepts_or_rejects_its_quotes(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    with _authed_client(backend_main) as test_client:
        mission_id = _create_mission(test_client)
        quote_id = test_client.post(
            "/api/bot/quotes",
            json={"mission_id": mission_id, "lines": [{"description": "Travail complet", "unit_price": 90.0}], "currency": "USD", "delay_hours": 3},
            headers=_as(7),
        ).json()["quote"]["id"]

        for action in ("accept", "reject"):
            intruder = test_client.post(f"/api/bot/quotes/{quote_id}/{action}", headers=_as(7))
            assert intruder.status_code == 403
            assert intruder.json()["detail"] == {"code": "not_mission_client"}
        assert test_client.post(f"/api/bot/quotes/{quote_id}/accept", headers=_as(42)).json()["quote"]["status"] == "accepted"


def test_a_wallet_is_only_read_by_its_owner(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _credit_client_wallet(database_module, 42, 30.0)

    with _authed_client(backend_main) as test_client:
        assert test_client.get("/api/me/wallet", headers=_as(42)).json()["wallet"]["wallet_balance_usd"] == 30.0
        assert test_client.get("/api/me/wallet", headers=_as(7)).json()["wallet"]["wallet_balance_usd"] == 0.0
        assert test_client.get("/api/bot/wallets/42").status_code == 404, "plus de lecture du wallet d'autrui"


def test_an_amicable_agreement_is_proposed_by_the_client_and_accepted_by_the_provider(tmp_path, monkeypatch, backend_db_url):
    backend_main, database_module = _reload_backend_with_db(monkeypatch, backend_db_url)
    _grant_admin(database_module, 1)

    sent = []
    boite_envoi.record_telegram(monkeypatch, lambda telegram_id, text, markup: sent.append((telegram_id, markup)))

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        _fund(test_client, mission_id=mission_id, quote_id=quote_id)
        test_client.post(f"/api/bot/missions/{mission_id}/dispute", json={"reason": "Travail non fait"}, headers=_as(42))
        path = f"/api/bot/missions/{mission_id}/dispute/offers"

        by_provider = test_client.post(path, json={"kind": "release"}, headers=_as(7))
        assert by_provider.status_code == 403
        assert by_provider.json()["detail"]["code"] == "not_mission_client"

        sent.clear()
        proposed = test_client.post(path, json={"kind": "split", "provider_percentage": 50}, headers=_as(42))
        assert proposed.status_code == 200
        offer = proposed.json()["money"]["dispute_offers"][0]
        assert (offer["state"], offer["provider_amount"], offer["client_amount"]) == ("pending", "45.00", "50.00")
        assert [telegram_id for telegram_id, _ in sent] == [7]
        assert "doffer_ok_" in str(sent[0][1])

        # Rejeu identique : rien de nouveau, personne n'est prévenu deux fois.
        sent.clear()
        assert test_client.post(path, json={"kind": "split", "provider_percentage": 50}, headers=_as(42)).status_code == 200
        assert sent == []
        other = test_client.post(path, json={"kind": "refund"}, headers=_as(42))
        assert other.status_code == 409 and other.json()["detail"]["code"] == "offer_pending"

        by_client = test_client.post(f"{path}/{offer['id']}/accept", headers=_as(42))
        assert by_client.status_code == 403 and by_client.json()["detail"]["code"] == "offer_not_for_you"

        accepted = test_client.post(f"{path}/{offer['id']}/accept", headers=_as(7))
        assert accepted.status_code == 200
        assert accepted.json()["mission"]["payment_status"] == "split"
        assert accepted.json()["money"]["settlement"]["provider_amount"] == "45.00"
        assert test_client.get("/api/me/wallet", headers=_as(7)).json()["wallet"]["wallet_balance_usd"] == 45.0
        assert test_client.get("/api/me/wallet", headers=_as(42)).json()["wallet"]["wallet_balance_usd"] == 50.0
        assert sorted(telegram_id for telegram_id, _ in sent) == [1, 42]

        sent.clear()
        again = test_client.post(f"{path}/{offer['id']}/accept", headers=_as(7))
        assert again.status_code == 200 and sent == []


def test_a_declined_agreement_keeps_the_dispute_and_whatsapp_cannot_answer_as_provider(tmp_path, monkeypatch, backend_db_url):
    backend_main, _ = _reload_backend_with_db(monkeypatch, backend_db_url)

    sent = []
    boite_envoi.record_telegram(monkeypatch, lambda telegram_id, text, markup: sent.append((telegram_id, markup)))
    assert backend_main.is_provider_action(backend_main.accept_dispute_settlement)
    assert backend_main.is_provider_action(backend_main.decline_dispute_settlement)

    with _authed_client(backend_main) as test_client:
        mission_id, quote_id = _setup_mission_with_quote(test_client, amount=100.0)
        _fund(test_client, mission_id=mission_id, quote_id=quote_id)
        test_client.post(f"/api/bot/missions/{mission_id}/dispute", json={"reason": "Travail non fait"}, headers=_as(42))
        path = f"/api/bot/missions/{mission_id}/dispute/offers"
        offer_id = test_client.post(path, json={"kind": "redo"}, headers=_as(42)).json()["money"]["dispute_offers"][0]["id"]

        sent.clear()
        declined = test_client.post(f"{path}/{offer_id}/decline", headers=_as(7))
        assert declined.status_code == 200
        assert declined.json()["mission"]["status"] == "disputed"
        assert declined.json()["money"]["dispute_offers"][0]["state"] == "declined"
        assert [telegram_id for telegram_id, _ in sent] == [42]
        assert "doffer_new_" in str(sent[0][1])

        late = test_client.post(f"{path}/{offer_id}/accept", headers=_as(7))
        assert late.status_code == 409 and late.json()["detail"]["code"] == "offer_closed"
