"""Mode maintenance (backend/app/maintenance.py), décisions de Ben du
23/12/2026 : un interrupteur `service` comme les autres ; coupé, les bots et
l'application répondent « en maintenance » à tous sauf aux admins ; les
délais des clients ne se déclenchent pas, puis sont repoussés à la
réouverture du temps que chacun a perdu."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app import interrupteurs, maintenance
from backend.tests import boite_envoi, profils_de_test
from backend.tests.test_app_public_api import (  # noqa: F401 (fixtures)
    API,
    VERSION,
    Phone,
    alerts,
    bearer,
    client,
    env,
    login,
)
from backend.tests.test_main import TEST_API_KEY, _as
from backend.tests.test_main import _reload_backend_with_db as _reload_main
from backend.tests.test_tasks import _paid_and_finished_mission, _reload_backend_with_db, _seed_mission_with_quote, acc

SERVICE = interrupteurs.SERVICE
ADMIN_ID = 900
CUT_AT = datetime(2026, 12, 23, 8, 0)
REOPENED_AT = CUT_AT + timedelta(hours=3)


@pytest.fixture
def clock(monkeypatch):
    """Heure des interrupteurs, réglée par le test."""
    now = {"value": CUT_AT}
    monkeypatch.setattr(interrupteurs, "_utcnow", lambda: now["value"])
    return now


def cut(db, reason="mise à jour du serveur"):
    return interrupteurs.switch(db, SERVICE, open=False, reason=reason, source="cli")


def reopen(db, reason="mise à jour terminée"):
    return interrupteurs.switch(db, SERVICE, open=True, reason=reason, source="cli")


@pytest.fixture
def timers(monkeypatch, backend_db_url):
    """Base jetable et tâches planifiées branchées dessus."""
    database, tasks = _reload_backend_with_db(monkeypatch, backend_db_url)
    from backend.app import crud, ledger, models

    return database, tasks, crud, ledger, models


# --- Les délais ne se déclenchent pas pendant la maintenance ---------------------


def test_no_deadline_fires_while_nexishub_is_under_maintenance(timers):
    database, tasks, crud, ledger, models = timers
    with database.SessionLocal() as db:
        profils_de_test.client(db, 1)
        profils_de_test.provider(db, 7, "Prestataire Test")
        _paid_and_finished_mission(db, ledger, crud, 1)
        db.get(models.BotMission, 1).release_after = datetime.utcnow() - timedelta(minutes=1)
        db.commit()
        _seed_mission_with_quote(db, crud, models, 2, datetime.utcnow() - timedelta(hours=73))
        cut(db)

    assert tasks.release_auto_confirmed_missions() == 0
    assert tasks.check_expired_quotes() == 0
    assert tasks.execute_due_dispute_decisions(datetime.utcnow() + timedelta(days=30)) == 0
    assert tasks.expire_settlement_offers(datetime.utcnow() + timedelta(days=30)) == 0
    assert tasks.send_provider_reminders() == 0

    with database.SessionLocal() as db:
        assert db.get(models.BotMission, 1).status == "awaiting_confirmation"
        assert ledger.balance(db, ledger.ESCROW, 1, "USD") == ledger.to_money("10.00")
        assert ledger.wallet_balances(db, acc(db, 7)).get("USD", ledger.to_money(0)) == ledger.to_money(0)
        assert db.query(models.BotQuote).filter_by(mission_id=2).one().status == "pending"


def test_the_money_rules_refuse_on_their_own_during_maintenance(timers):
    """Même appelées hors des tâches, les règles revérifient sous verrou."""
    database, _, crud, ledger, models = timers
    with database.SessionLocal() as db:
        profils_de_test.client(db, 1)
        profils_de_test.provider(db, 7, "Prestataire Test")
        _paid_and_finished_mission(db, ledger, crud, 1)
        db.get(models.BotMission, 1).release_after = datetime.utcnow() - timedelta(minutes=1)
        db.commit()
        cut(db)

        for action in (
            lambda: ledger.auto_release(db, 1),
            lambda: ledger.execute_dispute_decision(db, 1),
            lambda: ledger.expire_dispute_settlement(db, 1),
            lambda: crud.expire_stale_quotes(db),
        ):
            with pytest.raises(ledger.MoneyError) as refused:
                action()
            assert (refused.value.code, refused.value.http_status) == ("maintenance", 503)
            db.rollback()
        assert db.get(models.BotMission, 1).status == "awaiting_confirmation"


# --- Réouverture : délais repoussés du temps perdu ------------------------------


def _disputed(db, crud, ledger, mission_id, *, offer=False, decision=False):
    """Litige avec une proposition d'accord du client et/ou une décision de
    NexisHub (une décision ferme la proposition encore ouverte)."""
    _paid_and_finished_mission(db, ledger, crud, mission_id)
    ledger.open_dispute(db, mission_id, acc(db, 1), "Travail bâclé")
    if offer:
        ledger.propose_dispute_settlement(db, mission_id, acc(db, 1), kind="refund")
    if decision:
        ledger.decide_dispute(
            db, mission_id, decision="split", admin_account_id=acc(db, ADMIN_ID), admin_telegram_id=ADMIN_ID,
            provider_percentage=50,
        )


def test_reopening_pushes_every_running_deadline_by_the_maintenance(timers, clock):
    database, tasks, crud, ledger, models = timers
    lost = REOPENED_AT - CUT_AT
    with database.SessionLocal() as db:
        profils_de_test.client(db, 1)
        profils_de_test.provider(db, 7, "Prestataire Test")
        profils_de_test.admin(db, ADMIN_ID)
        _paid_and_finished_mission(db, ledger, crud, 1)
        _paid_and_finished_mission(db, ledger, crud, 2)
        _seed_mission_with_quote(db, crud, models, 3, CUT_AT - timedelta(hours=10))
        _disputed(db, crud, ledger, 4, offer=True)
        _disputed(db, crud, ledger, 5, decision=True)
        running, overdue = db.get(models.BotMission, 1), db.get(models.BotMission, 2)
        running.release_after = CUT_AT + timedelta(hours=1)  # encore 1 h quand la maintenance commence
        overdue.release_after = CUT_AT - timedelta(minutes=5)  # déjà échu : le client avait eu ses 48 h
        offer = ledger.settlement_offers(db, 4)[0]
        offer.proposed_at, offer.expires_at = CUT_AT - timedelta(hours=1), CUT_AT + timedelta(hours=47)
        decision = ledger.dispute_decisions(db, 5)[0]
        decision.decided_at, decision.execute_after = CUT_AT - timedelta(days=1), CUT_AT + timedelta(days=2)
        db.commit()
        quote_until = db.query(models.BotQuote).filter_by(mission_id=3).one().valid_until

        cut(db)
        clock["value"] = REOPENED_AT
        _, changed = reopen(db)
        assert changed

        db.expire_all()
        assert db.get(models.BotMission, 1).release_after == CUT_AT + timedelta(hours=1) + lost
        assert db.get(models.BotMission, 2).release_after == CUT_AT - timedelta(minutes=5)
        assert db.query(models.BotQuote).filter_by(mission_id=3).one().valid_until == quote_until + lost
        assert ledger.settlement_offers(db, 4)[0].expires_at == CUT_AT + timedelta(hours=47) + lost
        assert ledger.dispute_decisions(db, 5)[0].execute_after == CUT_AT + timedelta(days=2) + lost

        # Les admins voient ce qui a été prolongé.
        notices = [note.text for note in boite_envoi.messages(db, event_prefix="admin_money_switch")]
        assert any(
            "Service rouvert" in text and "maintenance de 3 h 00" in text and "1 libération(s)" in text and "1 devis" in text
            for text in notices
        )

        # Rouvrir encore ne prolonge rien une seconde fois.
        clock["value"] = REOPENED_AT + timedelta(hours=5)
        assert reopen(db)[1] is False
        db.expire_all()
        assert db.get(models.BotMission, 1).release_after == CUT_AT + timedelta(hours=1) + lost


def test_a_deadline_opened_during_maintenance_gets_back_only_the_time_it_lost(timers, clock):
    """Un admin peut trancher un litige pendant la maintenance : les 3 jours
    de contestation des parties sont repoussés du temps entre la décision et
    la réouverture, pas de toute la maintenance."""
    database, _, crud, ledger, models = timers
    with database.SessionLocal() as db:
        profils_de_test.client(db, 1)
        profils_de_test.provider(db, 7, "Prestataire Test")
        _disputed(db, crud, ledger, 1, decision=True)
        cut(db)
        decision = ledger.dispute_decisions(db, 1)[0]
        decision.decided_at = CUT_AT + timedelta(hours=2)
        decision.execute_after = decision.decided_at + timedelta(days=3)
        db.commit()

        clock["value"] = REOPENED_AT
        reopen(db)

        db.expire_all()
        assert ledger.dispute_decisions(db, 1)[0].execute_after == CUT_AT + timedelta(hours=2, days=3) + timedelta(hours=1)


def test_a_contested_or_executed_decision_and_a_closed_offer_never_move(timers, clock):
    database, _, crud, ledger, models = timers
    with database.SessionLocal() as db:
        profils_de_test.client(db, 1)
        profils_de_test.provider(db, 7, "Prestataire Test")
        _disputed(db, crud, ledger, 1, offer=True, decision=True)
        decision = ledger.dispute_decisions(db, 1)[0]
        decision.decided_at, decision.contested_at = CUT_AT - timedelta(hours=1), CUT_AT - timedelta(minutes=30)
        decision.execute_after = CUT_AT + timedelta(days=2)
        offer = ledger.settlement_offers(db, 1)[0]
        offer.expires_at = CUT_AT + timedelta(hours=10)
        db.commit()
        before = (decision.execute_after, offer.status, offer.expires_at)

        cut(db)
        clock["value"] = REOPENED_AT
        reopen(db)

        db.expire_all()
        decision, offer = ledger.dispute_decisions(db, 1)[0], ledger.settlement_offers(db, 1)[0]
        assert decision.execute_after == before[0]
        # La décision a annulé la proposition (statut fermé) : rien à prolonger.
        assert (offer.status, offer.expires_at) == (before[1], before[2])
        assert offer.status != "pending"


def test_the_service_switch_is_journaled_like_the_money_switches(timers, clock):
    database, _, _, _, models = timers
    with database.SessionLocal() as db:
        cut(db)
        assert not maintenance.is_running(db)
        assert interrupteurs.is_open(db, interrupteurs.COLLECTIONS)  # les flux d'argent ne bougent pas
        clock["value"] = REOPENED_AT
        reopen(db)
        events = db.query(models.MoneySwitchEvent).order_by(models.MoneySwitchEvent.id).all()
        assert [(event.name, event.is_open, event.at) for event in events] == [
            (SERVICE, False, CUT_AT), (SERVICE, True, REOPENED_AT)
        ]
        assert maintenance.is_running(db)


def test_server_command_puts_nexishub_in_maintenance_and_back(timers, capsys):
    database, *_ = timers
    assert interrupteurs.main(["couper", "service", "--raison", "migration de la base"]) == 0
    assert "Service coupé (maintenance)." in capsys.readouterr().out
    assert interrupteurs.main(["etat"]) == 0
    assert "Service : COUPÉ (MAINTENANCE)" in capsys.readouterr().out
    assert interrupteurs.main(["rouvrir", "service", "--raison", "fini"]) == 0
    assert "Service ouvert." in capsys.readouterr().out
    with database.SessionLocal() as db:
        assert maintenance.is_running(db)


# --- API des bots ----------------------------------------------------------------


def test_bots_get_maintenance_except_admins_payments_and_health(monkeypatch, backend_db_url):
    backend_main, database = _reload_main(monkeypatch, backend_db_url)
    bots = TestClient(backend_main.app)
    bots.headers["X-API-Key"] = TEST_API_KEY
    with database.SessionLocal() as db:
        profils_de_test.client(db, 42)
        profils_de_test.admin(db, ADMIN_ID)
        cut(db)

    refused = bots.get("/api/me/profile", headers=_as(42))
    assert refused.status_code == 503
    assert refused.json() == {"detail": {"code": "maintenance"}}
    # Les bots lisent l'état du service et le catalogue pour démarrer et
    # répondre « en maintenance » dans la langue de la personne.
    assert bots.get("/api/service-status").json() == {"status": "ok", "maintenance": True}
    assert bots.get("/api/service-status", headers=_as(42)).json()["language"] == "fr"
    assert bots.get("/api/service-status", headers=_as(43)).json()["language"] is None
    assert bots.get("/api/services").status_code == 200
    assert bots.get("/api/bot/telegram/42/language").json()["language"] in ("fr", "ln", "en")
    assert bots.get("/api/me/missions?role=client", headers=_as(42)).status_code == 503

    # L'admin garde ses outils, dont la réouverture depuis Telegram.
    assert bots.get("/api/bot/admin/money-switches", headers=_as(ADMIN_ID)).status_code == 200
    reopened = bots.post(
        "/api/bot/admin/money-switches/service", json={"open": True, "reason": "fini"}, headers=_as(ADMIN_ID)
    )
    assert reopened.status_code == 200 and reopened.json()["changed"]
    assert bots.get("/api/me/profile", headers=_as(42)).status_code == 200
    assert bots.get("/api/service-status").json()["maintenance"] is False

    with database.SessionLocal() as db:
        cut(db)
    assert bots.get("/health/live").status_code == 200
    # Le retour d'un opérateur de paiement n'est pas refusé pour maintenance.
    webhook = bots.post("/api/payments/webhook/inconnu", json={})
    assert webhook.status_code != 503


def test_meta_callbacks_are_never_refused_for_maintenance(monkeypatch, backend_db_url):
    """Statuts des notifications et événements du compte relayés par le
    service WhatsApp : des retours de Meta, comme ceux des opérateurs de
    paiement, jamais refusés pour maintenance."""
    monkeypatch.setenv("BACKEND_API_KEY_WHATSAPP", "test-whatsapp-api-key-not-a-secret")
    backend_main, database = _reload_main(monkeypatch, backend_db_url)
    service = TestClient(backend_main.app)
    service.headers["X-API-Key"] = "test-whatsapp-api-key-not-a-secret"
    with database.SessionLocal() as db:
        cut(db)
    for path in ("/api/whatsapp/statuses", "/api/whatsapp/meta-events"):
        answer = service.post(path, json={}, headers={"Idempotency-Key": f"cle-{path[-8:]}"})
        assert answer.status_code == 422, (path, answer.text)  # lu, puis refusé pour son corps vide


def test_a_wrong_key_is_still_refused_before_the_maintenance_answer(monkeypatch, backend_db_url):
    backend_main, database = _reload_main(monkeypatch, backend_db_url)
    with database.SessionLocal() as db:
        cut(db)
    assert TestClient(backend_main.app).get("/api/me/profile", headers=_as(42)).status_code == 401


# --- API de l'application -------------------------------------------------------


def test_the_app_shows_maintenance_but_admins_and_sign_in_keep_working(client, env, alerts):  # noqa: F811
    database, _ = env
    person, admin_phone = Phone(), Phone()
    tokens = login(client, database, person, telegram_id=601, number="+243810000001")
    admin_tokens = login(client, database, admin_phone, telegram_id=ADMIN_ID, number="+243810000002")
    with database.SessionLocal() as db:
        profils_de_test.admin(db, ADMIN_ID)
        db.commit()

    assert client.get(f"{API}/config").json()["maintenance"] is False
    with database.SessionLocal() as db:
        cut(db)

    assert client.get(f"{API}/config").json()["maintenance"] is True
    refused = client.get(f"{API}/me", headers=bearer(tokens))
    assert refused.status_code == 503 and refused.json() == {"detail": {"code": "maintenance"}}
    assert client.get(f"{API}/catalog", headers=VERSION).status_code == 503
    # Une session invalide reçoit aussi « en maintenance », pas « reconnectez-vous ».
    assert client.get(f"{API}/me", headers={**VERSION, "Authorization": "Bearer faux"}).status_code == 503
    # Une app trop ancienne reste invitée à se mettre à jour.
    assert client.get(f"{API}/me", headers={"X-App-Version": "0.0.1"}).status_code == 426

    # La connexion reste ouverte : un admin renouvelle sa session.
    from backend.app import app_sessions

    signature = admin_phone.sign(app_sessions.refresh_message(admin_tokens["refresh_token"]))
    renewed = client.post(
        f"{API}/auth/refresh", json={"refresh_token": admin_tokens["refresh_token"], "signature": signature}, headers=VERSION
    )
    assert renewed.status_code == 200, renewed.text
    assert client.get(f"{API}/me", headers=bearer(renewed.json())).status_code == 200

    with database.SessionLocal() as db:
        reopen(db)
    assert client.get(f"{API}/me", headers=bearer(tokens)).status_code == 200
    assert client.get(f"{API}/config").json()["maintenance"] is False
