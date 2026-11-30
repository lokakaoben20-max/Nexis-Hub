"""Dossiers WhatsApp, depuis le bot jusqu'au registre des missions et au bot admin."""

import asyncio
from datetime import datetime, timezone
import uuid

from httpx import ASGITransport

from backend.app import whatsapp_recovery
from backend.tests.test_whatsapp_channel import BSUID, OTHER_BSUID, WHATSAPP_KEY, as_telegram, as_whatsapp
from backend.tests import test_whatsapp_paiement as payment
from backend.tests.test_whatsapp_paiement import (
    TELEGRAM_CLIENT, _accepted_mission_on_telegram, _credit, _wallet, verified_provider,
)
from whatsapp_bot import meta
from whatsapp_bot.backend import Backend
from whatsapp_bot.conversation import RECOVERY_START, STEP_RECOVERY, Conversation, Links

api = payment.api
backend = payment.backend

URL = "/api/whatsapp/recovery"
OLD_PHONE = "+243810001234"
NEW_PHONE = "+243810009876"
PAID_AT = datetime(2026, 11, 29, 23, 50, tzinfo=timezone.utc)
NOW = PAID_AT.replace(tzinfo=None)
RECEIVED = {"status": "ok", "received": True}


def _paid_mission(api, backend, monkeypatch):
    from backend.app import admins, app_auth
    from backend.app.models import BotMission, MoneyOperation, ProviderProfile

    monkeypatch.setenv("APP_CODE_HMAC_KEY", "test-recovery-hmac-key-not-a-secret-01234")
    monkeypatch.setattr(whatsapp_recovery, "_now", lambda: NOW)
    verified_provider(api, backend)
    mission_id, quote = _accepted_mission_on_telegram(api, amount="37.35")
    telegram = as_telegram(TELEGRAM_CLIENT)
    _credit(api, backend, telegram, 100)
    funded = api.post(f"/api/bot/missions/{mission_id}/fund", json={"method": "wallet", "quote_id": quote}, headers=telegram)
    assert funded.status_code == 200, funded.json()
    account_id = api.get("/api/me/profile", headers=telegram).json()["account_id"]
    with backend.database.SessionLocal() as db:
        admins.grant(db, 99, "Examiner des demandes de récupération")
        assert app_auth.prove_phone(db, account_id, OLD_PHONE)
        mission = db.get(BotMission, mission_id)
        provider = db.query(ProviderProfile).filter_by(account_id=mission.provider_account_id).one()
        provider.full_name = "Élodie Mbala"
        db.query(MoneyOperation).filter_by(mission_id=mission_id, phase="funding").one().created_at = NOW
        db.commit()
        answers = {
            "previous_phone": OLD_PHONE, "phone": NEW_PHONE, "paid_on": "30/11/2026",
            "amount": "37,35 USD", "commune": mission.commune, "provider": "Elodie  MBALA",
        }
    return account_id, answers


def _submit(api, answers, *, sender=BSUID, key=None):
    headers = {**as_whatsapp(sender), "Idempotency-Key": key or f"wamid.{uuid.uuid4().hex}"}
    return api.post(URL, json=answers, headers=headers)


def test_matching_answers_alert_admin_with_no_sensitive_answers_and_keep_wallet(api, backend, monkeypatch):
    from backend.app.models import AuthEvent, Notification, WhatsAppRecovery

    account_id, answers = _paid_mission(api, backend, monkeypatch)
    balance = _wallet(api, as_telegram())
    key = "wamid.recovery-first"
    assert _submit(api, answers, key=key).json() == RECEIVED
    replay = _submit(api, answers, key=key)
    assert replay.json() == RECEIVED and replay.headers["Idempotent-Replayed"] == "true"
    assert _submit(api, answers).json() == RECEIVED
    assert _submit(api, {**answers, "amount": "25 USD"}, key=key).status_code == 409
    with backend.database.SessionLocal() as db:
        case = db.query(WhatsAppRecovery).one()
        assert case.evidence_matches is True and case.account_id == account_id
        path = f"/api/bot/admin/whatsapp-recoveries/{case.id}"
        assert OLD_PHONE not in case.previous_phone_digest and NEW_PHONE not in case.new_phone_digest
        alert = db.query(Notification).filter_by(event_key=f"admin_wa_recovery:{case.id}").one()
        assert alert.params == {"recovery_id": case.id}
        assert db.query(AuthEvent).filter_by(type="wa_recovery_submitted", result="matched").count() == 1

    assert api.get(path, headers=as_telegram()).status_code == 403
    assert api.get(path, headers=as_whatsapp()).status_code == 403
    review = api.get(path, headers=as_telegram(99)).json()["case"]
    assert set(review) == {"id", "account_id", "created_at"}
    assert api.get("/api/me/profile", headers=as_whatsapp()).json()["account_id"] is None
    assert _wallet(api, as_telegram()) == balance


def test_wrong_answer_unknown_number_and_rate_limit_have_same_response(api, backend, monkeypatch):
    from backend.app.models import Notification, WhatsAppRecovery

    _, answers = _paid_mission(api, backend, monkeypatch)
    assert _submit(api, {**answers, "paid_on": "29/11/2026"}).json() == RECEIVED
    assert _submit(api, {**answers, "previous_phone": NEW_PHONE}).json() == RECEIVED
    assert _submit(api, {**answers, "provider": "Élodie"}, sender=OTHER_BSUID).json() == RECEIVED
    assert _submit(api, {**answers, "amount": "37,35 CDF"}, sender=OTHER_BSUID).json() == RECEIVED
    # Chaque ancien numéro limite ses essais même depuis plusieurs expéditeurs.
    assert _submit(api, answers, sender="CD.987654321").json() == RECEIVED
    # Le quota de l'expéditeur suit aussi ses essais vers d'autres numéros.
    assert _submit(api, {**answers, "previous_phone": NEW_PHONE}).json() == RECEIVED
    assert _submit(api, {**answers, "previous_phone": "+243810000777"}).json() == RECEIVED
    with backend.database.SessionLocal() as db:
        cases = db.query(WhatsAppRecovery).all()
        assert len(cases) == 5 and not any(case.evidence_matches for case in cases)
        assert db.query(Notification).filter(Notification.event_key.like("admin_wa_recovery:%")).count() == 0


def test_whatsapp_bot_submits_in_one_message_without_storing_answers(api, backend, monkeypatch):
    _, answers = _paid_mission(api, backend, monkeypatch)
    conversation = Conversation(Backend("http://backend", WHATSAPP_KEY, transport=ASGITransport(app=backend.app)), Links())
    choose = meta.Incoming("wamid.recovery-start", BSUID, NEW_PHONE, meta.CHOICE, choice=RECOVERY_START)
    started = asyncio.run(conversation.handle(choose, {"language": "fr"}))
    assert started.state == {"step": STEP_RECOVERY, "language": "fr"}
    fields = ("previous_phone", "paid_on", "amount", "commune", "provider")
    message = meta.Incoming(
        "wamid.recovery-submit", BSUID, NEW_PHONE, meta.TEXT, text="\n".join(answers[field] for field in fields),
    )
    submitted = asyncio.run(conversation.handle(message, started.state))
    assert submitted.state == {}
    assert len(submitted.messages) == 1 and "Ton message a été reçu" in submitted.messages[0].body


def test_concurrent_recovery_submissions_share_the_old_number_quota(api, backend, monkeypatch, backend_db_url):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    import pytest

    from backend.app.models import WhatsAppRecovery

    if not backend_db_url.startswith("postgresql"):
        pytest.skip("Les verrous transactionnels de quota sont ceux de PostgreSQL.")
    _, answers = _paid_mission(api, backend, monkeypatch)
    ready = Barrier(4)

    def send(index):
        ready.wait(timeout=10)
        return _submit(api, {**answers, "amount": "1 USD"}, sender=f"CD.123987{index}").json()

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert list(executor.map(send, range(4), timeout=30)) == [RECEIVED] * 4
    with backend.database.SessionLocal() as db:
        assert db.query(WhatsAppRecovery).count() == whatsapp_recovery.MAX_ATTEMPTS
