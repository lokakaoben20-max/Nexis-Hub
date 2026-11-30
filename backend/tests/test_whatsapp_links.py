"""Liaison et contestation avec les vraies routes et un expéditeur simulé."""

from datetime import timedelta
import uuid

from backend.app import ledger, notifications, notify, whatsapp_links
from backend.tests import test_whatsapp_channel as fixtures
from backend.tests.test_whatsapp_channel import OTHER_BSUID, as_telegram, as_whatsapp

backend = fixtures.backend
client = fixtures.client


PHONE = "+243810000001"


def _prepare(client, backend, monkeypatch):
    monkeypatch.setenv("APP_CODE_HMAC_KEY", "cle-de-test-liaison-whatsapp-0123456789")
    assert client.put("/api/me/client-profile", headers=as_telegram(), json={"first_name": "Mado"}).status_code == 200
    with backend.database.SessionLocal() as db:
        account_id = ledger.account_id_for(db, ledger.TELEGRAM, 42)
        assert backend.app_auth.prove_phone(db, account_id, PHONE)
        ledger.record_opening_balance(db, account_id, "USD", 25)
        db.commit()
    return account_id


def _post(client, path, *, key=None, bsuid=fixtures.BSUID, **body):
    headers = {**as_whatsapp(bsuid), "Idempotency-Key": key or f"wamid.{uuid.uuid4().hex}"}
    response = client.post(f"/api/whatsapp/link/{path}", headers=headers, json={"phone": PHONE, **body})
    assert response.status_code == 200, response.json()
    return response.json()["link_result"]


def _read_code(backend, monkeypatch):
    from backend.app.models import Notification, WhatsAppLink

    captured = []

    def send(transport, method, body, markup):
        captured.append(body)
        return notifications.Outcome("sent", message_id="1")

    monkeypatch.setattr(notify.TelegramTransport, "_call", send)
    with backend.database.SessionLocal() as db:
        link = db.query(WhatsAppLink).order_by(WhatsAppLink.id.desc()).first()
        notice = db.query(Notification).filter_by(event_key=f"wa_link_code:{link.id}").one()
        assert notice.params == {"link_id": link.id}
        assert notify.TelegramTransport().send(db, notice).kind == "sent"
        assert captured[0]["chat_id"] == "42"
        code = next(word.rstrip(".") for word in captured[0]["text"].split() if word.rstrip(".").isdigit())
        return link.id, code


def test_link_and_contest_preserve_the_account_and_its_balance(client, backend, monkeypatch):
    account_id = _prepare(client, backend, monkeypatch)
    assert _post(client, "start") == "sent"
    assert _post(client, "start") == "sent"
    link_id, code = _read_code(backend, monkeypatch)
    wrong_actor = client.post("/api/whatsapp/link/confirm", headers={
        **as_whatsapp(OTHER_BSUID), "Idempotency-Key": "wamid.other",
    }, json={"phone": PHONE, "code": code})
    assert wrong_actor.json()["link_result"] == "unavailable"
    assert client.get("/api/me/profile", headers=as_whatsapp()).json()["account_id"] is None

    assert _post(client, "confirm", code=code, key="wamid.correct") == "linked"
    assert _post(client, "confirm", code=code, key="wamid.correct") == "linked"
    assert _post(client, "confirm", code=code) == "expired"
    assert client.get("/api/me/profile", headers=as_whatsapp()).json()["account_id"] == account_id
    assert client.get("/api/me/wallet", headers=as_whatsapp()).json() == client.get("/api/me/wallet", headers=as_telegram()).json()

    url = f"/api/bot/whatsapp-links/{link_id}/contest"
    assert client.post(url, headers=as_telegram(99)).status_code == 404
    for _ in range(2):
        assert client.post(url, headers=as_telegram()).json()["suspended"] is True
    assert client.get("/api/me/wallet", headers=as_whatsapp()).status_code == 403
    assert client.get("/api/me/wallet", headers=as_telegram()).status_code == 200


def test_link_code_locks_at_five_failures_and_replays_count_once(client, backend, monkeypatch):
    _prepare(client, backend, monkeypatch)
    assert _post(client, "start") == "sent"
    _, code = _read_code(backend, monkeypatch)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(2):
        assert _post(client, "confirm", code=wrong, key="wamid.wrong") == "invalid"
    for _ in range(3):
        assert _post(client, "confirm", code=wrong) == "invalid"
    assert _post(client, "confirm", code=wrong) == "locked"
    assert _post(client, "start") == "locked"
    assert _post(client, "confirm", code=code) == "locked"


def test_link_code_expires(client, backend, monkeypatch):
    _prepare(client, backend, monkeypatch)
    assert _post(client, "start") == "sent"
    _, code = _read_code(backend, monkeypatch)
    now = whatsapp_links._now()
    monkeypatch.setattr(whatsapp_links, "_now", lambda: now + timedelta(minutes=10))
    assert _post(client, "confirm", code=code) == "expired"


def test_whatsapp_conversation_accepts_the_telegram_code(client, backend, monkeypatch):
    import asyncio

    from httpx import ASGITransport

    from backend.tests.test_whatsapp_channel import BSUID, WHATSAPP_KEY
    from whatsapp_bot import meta
    from whatsapp_bot.backend import Backend
    from whatsapp_bot.conversation import LINK_START, STEP_LINK_CODE, Conversation, Links

    _prepare(client, backend, monkeypatch)
    conversation = Conversation(
        Backend("http://backend", WHATSAPP_KEY, transport=ASGITransport(app=backend.app)), Links(),
    )

    async def choose():
        return await conversation.handle(meta.Incoming("wamid.start", BSUID, PHONE, meta.CHOICE, choice=LINK_START), {})

    prompted = asyncio.run(choose())
    assert prompted.state["step"] == STEP_LINK_CODE
    _, code = _read_code(backend, monkeypatch)

    async def enter():
        return await conversation.handle(meta.Incoming("wamid.confirm", BSUID, PHONE, meta.TEXT, text=code), prompted.state)

    confirmed = asyncio.run(enter())
    assert confirmed.state == {}
    assert isinstance(confirmed.messages[-1], meta.Menu)


def _legacy_client(client, backend, monkeypatch, telegram_id=42):
    monkeypatch.setenv("APP_CODE_HMAC_KEY", "cle-de-test-liaison-whatsapp-0123456789")
    headers = as_telegram(telegram_id)
    response = client.put("/api/me/client-profile", headers=headers, json={
        "first_name": "Mado", "phone_number": "081 (000)-00 01",
    })
    assert response.status_code == 200, response.json()
    with backend.database.SessionLocal() as db:
        account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id)
        assert backend.app_auth.account_with_proven_phone(db, PHONE) is None
    return account_id


def test_legacy_phone_only_becomes_verified_after_telegram_proof(client, backend, monkeypatch):
    from backend.app.models import NexisAccount

    account_id = _legacy_client(client, backend, monkeypatch)
    assert _post(client, "start") == "sent"
    with backend.database.SessionLocal() as db:
        assert db.get(NexisAccount, account_id).phone_verified_at is None
        assert ledger.account_id_for(db, ledger.WHATSAPP, fixtures.BSUID) is None

    _, code = _read_code(backend, monkeypatch)
    assert _post(client, "confirm", code=code) == "linked"
    with backend.database.SessionLocal() as db:
        assert backend.app_auth.account_with_proven_phone(db, PHONE).id == account_id
        assert ledger.account_id_for(db, ledger.WHATSAPP, fixtures.BSUID) == account_id


def test_ambiguous_legacy_phone_does_not_choose_a_telegram_account(client, backend, monkeypatch):
    from backend.app.models import WhatsAppLink

    _legacy_client(client, backend, monkeypatch)
    _legacy_client(client, backend, monkeypatch, telegram_id=43)
    assert _post(client, "start") == "unavailable"
    with backend.database.SessionLocal() as db:
        assert db.query(WhatsAppLink).count() == 0


def test_separate_legacy_registration_alerts_admin_and_keeps_balances_separate(client, backend, monkeypatch):
    from backend.app import admins
    from backend.app.models import Notification

    legacy_id = _legacy_client(client, backend, monkeypatch)
    with backend.database.SessionLocal() as db:
        admins.grant(db, 99, "Gérer les liaisons")
        ledger.record_opening_balance(db, legacy_id, "USD", 25)
        db.commit()

    for _ in range(2):
        assert fixtures.register(client, phone=PHONE, key="wamid.separate").status_code == 200
    with backend.database.SessionLocal() as db:
        separate_id = ledger.account_id_for(db, ledger.WHATSAPP, fixtures.BSUID)
        assert separate_id != legacy_id
        notices = db.query(Notification).filter_by(event_key=f"admin_wa_legacy_phone_conflict:{separate_id}").all()
        assert len(notices) == 1
        assert notices[0].params == {"account_id": separate_id}
    assert _post(client, "start") == "unavailable"


def test_changed_number_replaces_only_the_whatsapp_identity(client, backend, monkeypatch):
    new_phone = "+243810000090"
    account_id = _prepare(client, backend, monkeypatch)
    assert _post(client, "start") == "sent"
    _, first_code = _read_code(backend, monkeypatch)
    assert _post(client, "confirm", code=first_code) == "linked"
    assert _post(client, "start", bsuid=OTHER_BSUID, phone=new_phone, previous_phone=PHONE) == "sent"
    link_id, code = _read_code(backend, monkeypatch)

    assert _post(client, "confirm", bsuid=OTHER_BSUID, phone="+243810000091", code=code) == "unavailable"
    assert client.get("/api/me/wallet", headers=as_whatsapp()).status_code == 200
    for _ in range(2):
        assert _post(client, "confirm", bsuid=OTHER_BSUID, phone=new_phone, code=code, key="wamid.replace") == "linked"
    assert client.get("/api/me/wallet", headers=as_whatsapp()).status_code == 403
    assert client.get("/api/me/wallet", headers=as_whatsapp(OTHER_BSUID)).json() == client.get(
        "/api/me/wallet", headers=as_telegram()
    ).json()
    with backend.database.SessionLocal() as db:
        assert backend.app_auth.account_with_proven_phone(db, PHONE) is None
        assert backend.app_auth.account_with_proven_phone(db, new_phone).id == account_id
    assert client.post(f"/api/bot/whatsapp-links/{link_id}/contest", headers=as_telegram()).status_code == 200
    assert client.get("/api/me/wallet", headers=as_whatsapp(OTHER_BSUID)).status_code == 403


def test_number_change_refuses_a_number_owned_by_another_account(client, backend, monkeypatch):
    new_phone = "+243810000090"
    _prepare(client, backend, monkeypatch)
    assert _post(client, "start") == "sent"
    _, code = _read_code(backend, monkeypatch)
    assert _post(client, "confirm", code=code) == "linked"
    assert fixtures.register(client, bsuid=OTHER_BSUID, phone=new_phone).status_code == 200
    new_bsuid = "CD.987654321"
    assert _post(client, "start", bsuid=new_bsuid, phone=new_phone, previous_phone=PHONE) == "unavailable"
