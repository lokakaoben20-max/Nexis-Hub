"""Push des notifications (backend/app/push.py, notify_push.py, PR 2).

Faux serveurs de Google (jeton OAuth, FCM) et d'Apple (APNs) : les vraies
requêtes sont construites et signées, seule la réponse est simulée. Ce qui
est vérifié : la personne qui a des téléphones avec un jeton reçoit un push
par téléphone et rien par son bot ; le bot prend le relais quand aucun push
ne part (ou qu'une alerte de mission n'est peut-être pas arrivée) ; un jeton
refusé n'est plus jamais essayé ; un push ne porte ni montant ni numéro ; un
service non configuré n'est pas tenté.
"""

import base64
import importlib
import json
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.tests import boite_envoi, profils_de_test  # noqa: E402

NOW = datetime(2030, 1, 7, 10, 0, 0)  # après les écritures, qui prennent l'heure réelle
FCM_TOKEN = "fcm-token-" + "a" * 140
FCM_TOKEN_2 = "fcm-token-" + "b" * 140
APNS_TOKEN = "c" * 64
PROJECT = "nexishub-test"
TEAM, KEY_ID, TOPIC = "TEAM123456", "KEY1234567", "com.nexishub.app"


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class FakeProviders:
    """Google (OAuth + FCM) et Apple (APNs). `fcm` / `apns` : réponses
    prévues, dans l'ordre ; par défaut, accepté."""

    def __init__(self, rsa_key, ec_key):
        self.rsa_public = rsa_key.public_key()
        self.ec_public = ec_key.public_key()
        self.oauth_calls = []
        self.fcm_sent = []
        self.apns_sent = []
        self.fcm = []
        self.apns = []

    def post(self, url, *, http2=False, **kwargs):
        if url == "https://oauth2.googleapis.com/token":
            assertion = kwargs["data"]["assertion"]
            header, claims, signature = assertion.split(".")
            # Signature RS256 vérifiée avec la clé publique du compte de service.
            self.rsa_public.verify(_b64decode(signature), f"{header}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())
            self.oauth_calls.append(json.loads(_b64decode(claims)))
            return httpx.Response(200, json={"access_token": f"ya29.token{len(self.oauth_calls)}", "expires_in": 3600})
        if url.startswith(f"https://fcm.googleapis.com/v1/projects/{PROJECT}/messages:send"):
            assert not http2
            self.fcm_sent.append((kwargs["headers"], kwargs["json"]))
            answer = self.fcm.pop(0) if self.fcm else (200, {"name": f"projects/{PROJECT}/messages/{len(self.fcm_sent)}"})
            if isinstance(answer, Exception):
                raise answer
            return httpx.Response(answer[0], json=answer[1])
        if url.startswith(("https://api.sandbox.push.apple.com/3/device/", "https://api.push.apple.com/3/device/")):
            assert http2, "APNs exige HTTP/2"
            jwt = kwargs["headers"]["authorization"].removeprefix("bearer ")
            header, claims, signature = jwt.split(".")
            raw = _b64decode(signature)
            der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
            self.ec_public.verify(der, f"{header}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
            self.apns_sent.append((url, kwargs["headers"], kwargs["json"]))
            answer = self.apns.pop(0) if self.apns else (200, None)
            if isinstance(answer, Exception):
                raise answer
            status, reason = answer
            return httpx.Response(status, headers={"apns-id": f"apns-{len(self.apns_sent)}"}, json={"reason": reason} if reason else None)
        raise AssertionError(f"Appel inattendu : {url}")


@pytest.fixture
def env(monkeypatch, backend_db_url, tmp_path):
    monkeypatch.setenv("DATABASE_URL", backend_db_url)
    monkeypatch.delenv("APP_ENV", raising=False)
    database = importlib.reload(importlib.import_module("backend.app.database"))
    models = importlib.reload(importlib.import_module("backend.app.models"))
    database.init_db()
    from backend.app import notifications, notify_push, push

    rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ec_key = ec.generate_private_key(ec.SECP256R1())
    account_file = tmp_path / "compte-de-service.json"
    account_file.write_text(json.dumps({
        "type": "service_account",
        "project_id": PROJECT,
        "client_email": "nexis@nexishub-test.iam.gserviceaccount.com",
        "private_key": rsa_key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ).decode(),
        "token_uri": "https://oauth2.googleapis.com/token",
    }))
    p8 = tmp_path / "AuthKey.p8"
    p8.write_bytes(ec_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    monkeypatch.setenv("FCM_CREDENTIALS_FILE", str(account_file))
    for name, value in (("APNS_KEY_FILE", str(p8)), ("APNS_KEY_ID", KEY_ID), ("APNS_TEAM_ID", TEAM), ("APNS_TOPIC", TOPIC)):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(notify_push, "FCM_CREDENTIALS", notify_push._FcmCredentials())
    monkeypatch.setattr(notify_push, "APNS_KEY", notify_push._ApnsKey())
    fake = FakeProviders(rsa_key, ec_key)
    monkeypatch.setattr(notify_push, "_http_post", fake.post)
    telegram = boite_envoi.TelegramRecorder()
    monkeypatch.setattr(
        notifications, "_TRANSPORTS",
        {"telegram": telegram.transport, "fcm": notify_push.FcmTransport(), "apns": notify_push.ApnsTransport()},
    )
    return database, models, notifications, push, fake, telegram


def _person(database, telegram_id=101, language="fr"):
    with database.SessionLocal() as db:
        return profils_de_test.client(db, telegram_id, language=language)


def _phone(database, models, push, account_id, platform="android", token=FCM_TOKEN, environment="test"):
    with database.SessionLocal() as db:
        device = models.Device(
            account_id=account_id, platform=platform, public_key="cle",
            key_thumbprint=uuid.uuid4().hex * 2, attestation="unverified", app_version="1.0",
            money_unlocked_at=NOW, created_at=NOW,
        )
        db.add(device)
        db.flush()
        from backend.app import app_sessions

        session, _access, _refresh = app_sessions._new_session(db, device, f"famille{device.id}", NOW, source_identity_id=None)
        if token is not None:
            push.save_token(
                db, device, session_id=session.id, service=push.SERVICE_OF_PLATFORM[platform], environment=environment,
                token=token, now=NOW,
            )
        db.commit()
        return device.id


def _quote(database, notifications, account_id, quote_id=1, mission_id=42):
    with database.SessionLocal() as db:
        created = notifications.enqueue(
            db, event_key=f"quote_rejected:{quote_id}", account_id=account_id,
            message_key="quote_rejected_provider_notify", params={"mission_id": mission_id},
        )
        db.commit()
        return created


def _mission_alert(database, notifications, account_id, mission_id=7):
    with database.SessionLocal() as db:
        notifications.enqueue(
            db, event_key=f"mission_alert:{mission_id}", account_id=account_id, message_key="new_mission_alert",
            params={"mission_id": mission_id, "service": {"$service": "plomberie"}, "commune": "Gombe",
                    "urgent": {"$yes_no": True}, "description": "Fuite"},
        )
        db.commit()


def _deliveries(database, models):
    """Envois des notifications des personnes (les alertes de l'équipe à part)."""
    with database.SessionLocal() as db:
        return [
            (row.channel, row.device_id, row.status)
            for row in db.query(models.NotificationDelivery)
            .join(models.Notification, models.Notification.id == models.NotificationDelivery.notification_id)
            .filter(models.Notification.audience == "person")
            .order_by(models.NotificationDelivery.id)
        ]


def _token(database, models, device_id):
    with database.SessionLocal() as db:
        return db.query(models.DevicePushToken).filter_by(device_id=device_id).one_or_none()


# --- Routage : le push d'abord ------------------------------------------------------------


def test_a_phone_with_a_token_gets_a_push_and_nothing_goes_to_the_bot(env):
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id)

    assert _quote(database, notifications, account_id) is True
    report = notifications.send_due(now=NOW)

    assert report.sent == 1 and telegram.sent == []
    assert _deliveries(database, models) == [("fcm", device_id, "sent")]
    [(headers, message)] = fake.fcm_sent
    assert headers["Authorization"] == "Bearer ya29.token1"
    body = message["message"]
    assert body["token"] == FCM_TOKEN
    assert body["notification"] == {"title": "Devis refusé", "body": "Le client n'a pas retenu votre devis pour la mission NXH-0042."}
    assert body["data"]["mission_id"] == "42" and body["data"]["kind"] == "quote_rejected"
    assert body["android"]["priority"] == "NORMAL" and body["android"]["notification"]["channel_id"] == "missions"
    # Jeton d'accès demandé pour FCM seulement, signé par le compte de service.
    assert fake.oauth_calls[0]["scope"] == "https://www.googleapis.com/auth/firebase.messaging"


def test_every_phone_of_the_person_gets_its_push_once(env):
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    android = _phone(database, models, push, account_id)
    iphone = _phone(database, models, push, account_id, platform="ios", token=APNS_TOKEN)

    _mission_alert(database, notifications, account_id)
    _mission_alert(database, notifications, account_id)  # événement rejoué
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW + timedelta(hours=1))

    assert sorted(_deliveries(database, models)) == sorted([("fcm", android, "sent"), ("apns", iphone, "sent")])
    assert len(fake.fcm_sent) == 1 and len(fake.apns_sent) == 1 and telegram.sent == []
    assert fake.fcm_sent[0][1]["message"]["android"]["priority"] == "HIGH"
    url, headers, body = fake.apns_sent[0]
    assert url == f"https://api.sandbox.push.apple.com/3/device/{APNS_TOKEN}"
    assert headers["apns-topic"] == TOPIC and headers["apns-push-type"] == "alert"
    assert body["aps"]["interruption-level"] == "time-sensitive"
    assert body["aps"]["alert"]["title"] == "Nouvelle demande"
    assert body["nexis"]["mission_id"] == "7"


def test_a_push_never_carries_an_amount_or_a_number(env):
    """Un retrait de 24 USD : le push dit qu'il est parti, rien de plus."""
    database, models, notifications, push, fake, _telegram = env
    account_id = _person(database)
    _phone(database, models, push, account_id)
    from backend.app import evenements

    with database.SessionLocal() as db:
        payout = type("Payout", (), {"status": "succeeded", "id": 9, "account_id": account_id, "amount": 25, "fee": 1, "currency": "USD"})()
        evenements.payout_changed(db, payout)
        db.commit()
    notifications.send_due(now=NOW)

    shown = json.dumps(fake.fcm_sent[0][1]["message"]["notification"], ensure_ascii=False)
    assert "USD" not in shown and not any(character.isdigit() for character in shown)


def test_the_oauth_token_of_google_is_kept_between_sends(env):
    database, models, notifications, push, fake, _telegram = env
    account_id = _person(database)
    _phone(database, models, push, account_id)
    _quote(database, notifications, account_id, 1)
    _quote(database, notifications, account_id, 2)

    notifications.send_due(now=NOW)

    assert len(fake.fcm_sent) == 2 and len(fake.oauth_calls) == 1


def test_without_push_configured_the_bot_receives(env, monkeypatch):
    database, models, notifications, push, fake, telegram = env
    monkeypatch.delenv("FCM_CREDENTIALS_FILE")
    account_id = _person(database)
    _phone(database, models, push, account_id)

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)

    assert [row[0] for row in _deliveries(database, models)] == ["telegram"]
    assert len(telegram.sent) == 1 and fake.fcm_sent == []


def test_alerts_of_the_team_are_never_pushed(env):
    database, models, notifications, push, fake, telegram = env
    with database.SessionLocal() as db:
        profils_de_test.admin(db, 900)
        db.commit()
    admin_id = _person(database, 900)
    _phone(database, models, push, admin_id)
    with database.SessionLocal() as db:
        notifications.enqueue_admins(db, event_key="admin_test:1", params=notifications.admin_text("Alerte"))
        db.commit()

    notifications.send_due(now=NOW)

    assert fake.fcm_sent == [] and len(telegram.sent) == 1


def test_media_after_a_request_is_not_pushed_and_the_link_code_stays_on_telegram(env):
    database, models, notifications, push, fake, _telegram = env
    account_id = _person(database)
    _phone(database, models, push, account_id)
    with database.SessionLocal() as db:
        notifications.enqueue(
            db, event_key="mission_alert_media:7:1", account_id=account_id, message_key="mission_photo_caption",
            params={"mission_id": 7}, media={"kind": "photo", "channel": "telegram", "id": "AgAD"},
        )
        notifications.enqueue(
            db, event_key="wa_link_code:1", account_id=account_id, message_key="wa_link_telegram_code", params={"link_id": 1},
        )
        db.commit()

    assert [row[0] for row in _deliveries(database, models)] == ["telegram"]  # le code seulement
    assert fake.fcm_sent == []


# --- Secours par le bot -------------------------------------------------------------------


def test_a_refused_token_is_disabled_and_the_bot_takes_over_without_alerting_the_team(env):
    database, models, notifications, push, fake, telegram = env
    with database.SessionLocal() as db:
        profils_de_test.admin(db, 900)
        db.commit()
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id)
    fake.fcm = [(404, {"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}})]

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW)

    assert _deliveries(database, models) == [("fcm", device_id, "failed"), ("telegram", None, "sent")]
    assert len(telegram.sent) == 1 and "NXH-0042" in telegram.sent[0][1]
    assert _token(database, models, device_id).disabled_reason == "fcm:UNREGISTERED"
    with database.SessionLocal() as db:
        assert db.query(models.Notification).filter(models.Notification.event_key.like("notification_failed:%")).count() == 0
    # Le jeton refusé n'est plus jamais essayé : la suite part par le bot.
    _quote(database, notifications, account_id, 2)
    notifications.send_due(now=NOW)
    assert len(fake.fcm_sent) == 1 and len(telegram.sent) == 2


def test_the_bot_waits_until_no_phone_can_still_receive(env):
    """Deux téléphones : l'un refuse, l'autre accepte. Le bot ne reçoit rien."""
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    _phone(database, models, push, account_id)
    _phone(database, models, push, account_id, token=FCM_TOKEN_2)
    fake.fcm = [(404, {"error": {"details": [{"errorCode": "UNREGISTERED"}]}})]

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW)

    assert sorted(row[2] for row in _deliveries(database, models)) == ["failed", "sent"]
    assert telegram.sent == []


def test_a_mission_alert_that_may_not_have_arrived_goes_to_the_bot(env):
    """Alerte de mission dont la réponse est perdue : peut-être pas arrivée
    (téléphones qui coupent les applis en arrière-plan). Le bot la reçoit
    aussi, sans attendre le renvoi du push."""
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id)
    fake.fcm = [httpx.ReadTimeout("lent")]

    _mission_alert(database, notifications, account_id)
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW)

    assert _deliveries(database, models) == [("fcm", device_id, "failed"), ("telegram", None, "sent")]
    assert len(telegram.sent) == 1
    # Le push incertain n'est pas renvoyé : la personne l'a déjà par son bot.
    notifications.send_due(now=NOW + timedelta(hours=1))
    assert len(fake.fcm_sent) == 1


def test_an_uncertain_push_of_an_ordinary_notification_waits_for_its_retry(env):
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id)
    fake.fcm = [httpx.ReadTimeout("lent")]

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW + timedelta(minutes=15))

    assert _deliveries(database, models) == [("fcm", device_id, "sent")]
    assert telegram.sent == [] and len(fake.fcm_sent) == 2


def test_without_a_bot_a_failed_push_leaves_the_notification_in_the_bell(env):
    database, models, notifications, push, fake, telegram = env
    with database.SessionLocal() as db:
        profils_de_test.admin(db, 900)
        account = models.NexisAccount(created_at=NOW, language="fr")
        db.add(account)
        db.commit()
        account_id = account.id
    device_id = _phone(database, models, push, account_id)
    fake.fcm = [(404, {"error": {"details": [{"errorCode": "UNREGISTERED"}]}})]

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)

    assert _deliveries(database, models) == [("fcm", device_id, "failed")]
    with database.SessionLocal() as db:
        from backend.app import cloche

        assert [item["kind"] for item in cloche.listing(db, account_id)["notifications"]] == ["quote_rejected"]
        assert db.query(models.Notification).filter(models.Notification.event_key.like("notification_failed:%")).count() == 0


def test_a_phone_cut_before_its_push_leaves_gets_nothing_and_the_bot_takes_over(env):
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id)
    _quote(database, notifications, account_id)
    from backend.app import app_sessions

    with database.SessionLocal() as db:
        device = db.get(models.Device, device_id)
        app_sessions._revoke_device(db, device, "revoked_by_owner", NOW)
        db.commit()
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW)

    assert fake.fcm_sent == []
    assert _token(database, models, device_id) is None
    assert _deliveries(database, models) == [("fcm", device_id, "failed"), ("telegram", None, "sent")]


def test_a_signed_out_phone_gets_no_push_even_if_its_token_stayed(env):
    """Session coupée ou expirée, jeton resté en base : le téléphone n'est
    plus visé, et un push déjà prévu n'y part pas."""
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    expired = _phone(database, models, push, account_id)
    revoked = _phone(database, models, push, account_id, platform="ios", token=APNS_TOKEN)
    _quote(database, notifications, account_id, 1)  # prévu pour les deux téléphones
    with database.SessionLocal() as db:
        db.query(models.AppSession).filter_by(device_id=expired).update(
            {"created_at": datetime(2019, 12, 1), "access_expires_at": datetime(2019, 12, 1, 1), "refresh_expires_at": datetime(2020, 1, 1)}
        )
        db.query(models.AppSession).filter_by(device_id=revoked).update({"revoked_at": datetime(2026, 1, 1), "revoked_reason": "logout"})
        db.commit()
    _quote(database, notifications, account_id, 2)

    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW)

    assert fake.fcm_sent == [] and fake.apns_sent == []
    assert len(telegram.sent) == 2
    assert _token(database, models, expired) is not None  # resservira à la reconnexion


def test_a_token_is_not_saved_for_a_session_cut_meanwhile(env):
    database, models, _notifications, push, _fake, _telegram = env
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id, token=None)
    with database.SessionLocal() as db:
        session = db.query(models.AppSession).filter_by(device_id=device_id).one()
        session.revoked_at, session.revoked_reason = datetime(2026, 1, 1), "logout"
        db.commit()
        with pytest.raises(push.PushRefused) as refusal:
            push.save_token(
                db, db.get(models.Device, device_id), session_id=session.id, service="fcm", environment="test",
                token=FCM_TOKEN, now=NOW,
            )
    assert refusal.value.http_status == 401
    assert _token(database, models, device_id) is None


# --- Réponses de Google et d'Apple --------------------------------------------------------


@pytest.mark.parametrize(
    ("answer", "kind"),
    [
        ((200, {"name": f"projects/{PROJECT}/messages/0:123"}), "sent"),
        ((200, {}), "uncertain"),
        ((429, {"error": {"status": "RESOURCE_EXHAUSTED", "details": [{"errorCode": "QUOTA_EXCEEDED"}]}}), "retry"),
        ((503, {"error": {"status": "UNAVAILABLE"}}), "retry"),
        ((404, {"error": {"details": [{"errorCode": "UNREGISTERED"}]}}), "refused"),
        ((404, {"error": {"status": "NOT_FOUND"}}), "refused"),
        ((403, {"error": {"details": [{"errorCode": "SENDER_ID_MISMATCH"}]}}), "refused"),
        ((401, {"error": {"details": [{"errorCode": "THIRD_PARTY_AUTH_ERROR"}]}}), "unconfigured"),
        ((400, {"error": {"status": "INVALID_ARGUMENT"}}), "refused"),
        (httpx.ConnectError("refusé"), "retry"),
        (httpx.ReadTimeout("lent"), "uncertain"),
    ],
)
def test_fcm_answers_are_read_safely(env, answer, kind):
    database, models, notifications, push, fake, _telegram = env
    from backend.app import notify_push

    account_id = _person(database)
    device_id = _phone(database, models, push, account_id)
    _quote(database, notifications, account_id)
    fake.fcm = [answer]
    with database.SessionLocal() as db:
        row = db.query(models.Notification).one()
        delivery = boite_envoi.delivery_of(db, row.id)
        outcome = notify_push.FcmTransport().send(db, row, delivery)
        db.commit()
    assert outcome.kind == kind
    # Seul « appli désinstallée ou jeton périmé » désactive le jeton : un
    # mauvais réglage du serveur ne désactive jamais les jetons en masse.
    disabled = _token(database, models, device_id).disabled_at is not None
    assert disabled == (isinstance(answer, tuple) and "UNREGISTERED" in json.dumps(answer[1]))


@pytest.mark.parametrize(
    ("answer", "kind", "disabled"),
    [
        ((200, None), "sent", False),
        ((410, "Unregistered"), "refused", True),
        ((400, "BadDeviceToken"), "refused", True),
        ((400, "DeviceTokenNotForTopic"), "refused", False),
        ((400, "PayloadTooLarge"), "refused", False),
        ((403, "ExpiredProviderToken"), "unconfigured", False),
        ((429, "TooManyRequests"), "retry", False),
        ((503, "ServiceUnavailable"), "retry", False),
        (httpx.ConnectError("refusé"), "retry", False),
        (httpx.RemoteProtocolError("coupé"), "uncertain", False),
    ],
)
def test_apns_answers_are_read_safely(env, answer, kind, disabled):
    database, models, notifications, push, fake, _telegram = env
    from backend.app import notify_push

    account_id = _person(database)
    device_id = _phone(database, models, push, account_id, platform="ios", token=APNS_TOKEN)
    _quote(database, notifications, account_id)
    fake.apns = [answer]
    with database.SessionLocal() as db:
        row = db.query(models.Notification).one()
        outcome = notify_push.ApnsTransport().send(db, row, boite_envoi.delivery_of(db, row.id))
        db.commit()
    assert outcome.kind == kind
    assert (_token(database, models, device_id).disabled_at is not None) == disabled


def test_an_apns_key_refused_by_apple_keeps_the_push_waiting(env):
    """Clé révoquée : le service est mis en pause, les admins le savent une
    fois, et la notification part par le bot au lieu d'attendre."""
    database, models, notifications, push, fake, telegram = env
    with database.SessionLocal() as db:
        profils_de_test.admin(db, 900)
        db.commit()
    account_id = _person(database)
    device_id = _phone(database, models, push, account_id, platform="ios", token=APNS_TOKEN)
    fake.apns = [(403, "InvalidProviderToken")]

    _quote(database, notifications, account_id, 1)
    report = notifications.send_due(now=NOW)
    assert report.waiting == 1 and len(fake.apns_sent) == 1

    notifications.send_due(now=NOW + timedelta(minutes=1))
    _quote(database, notifications, account_id, 2)  # pendant la pause : directement au bot
    notifications.send_due(now=NOW + timedelta(minutes=2))

    assert len(fake.apns_sent) == 1
    assert _deliveries(database, models) == [
        ("apns", device_id, "failed"), ("telegram", None, "sent"), ("telegram", None, "sent"),
    ]
    assert _token(database, models, device_id).disabled_at is None
    with database.SessionLocal() as db:
        alerts = db.query(models.Notification).filter(models.Notification.event_key.like("admin_push_refused:apns:%")).all()
        assert len(alerts) == 1 and alerts[0].audience == "admin"
        # Le message de l'admin part par son bot, jamais en push.
        assert db.query(models.NotificationDelivery).filter_by(notification_id=alerts[0].id).one().channel == "telegram"


def test_google_refusing_the_service_account_pauses_fcm_with_one_alert(env, monkeypatch):
    database, models, notifications, push, fake, telegram = env
    with database.SessionLocal() as db:
        profils_de_test.admin(db, 900)
        db.commit()
    account_id = _person(database)
    _phone(database, models, push, account_id)
    _phone(database, models, push, account_id, token=FCM_TOKEN_2)
    original = fake.post

    def refused_oauth(url, **kwargs):
        if url == "https://oauth2.googleapis.com/token":
            fake.oauth_calls.append("refusé")
            return httpx.Response(400, json={"error": "invalid_grant"})
        return original(url, **kwargs)

    from backend.app import notify_push

    monkeypatch.setattr(notify_push, "_http_post", refused_oauth)
    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)
    notifications.send_due(now=NOW + timedelta(minutes=1))

    assert fake.fcm_sent == [] and len(fake.oauth_calls) == 1
    assert [chat for chat, _text, _buttons in telegram.sent].count(101) == 1
    with database.SessionLocal() as db:
        assert db.query(models.Notification).filter(models.Notification.event_key.like("admin_push_refused:fcm:%")).count() == 1


def test_a_project_id_that_is_not_a_google_project_is_refused(env, tmp_path, monkeypatch):
    _database, _models, _notifications, _push, fake, _telegram = env
    from backend.app import notify_push

    account = json.loads(Path(notify_push._setting("FCM_CREDENTIALS_FILE")).read_text())
    account["project_id"] = "projet/../autre"
    forged = tmp_path / "projet.json"
    forged.write_text(json.dumps(account))
    monkeypatch.setenv("FCM_CREDENTIALS_FILE", str(forged))

    assert notify_push.FcmTransport().configured() is False


def test_the_apple_provider_token_is_not_renewed_twice_in_twenty_minutes(env):
    from backend.app import notify_push

    assert notify_push.APNS_KEY.load()
    first = notify_push.APNS_KEY.provider_token()
    notify_push.APNS_KEY.forget_provider_token()
    assert notify_push.APNS_KEY.provider_token() == first
    notify_push.APNS_KEY.issued_at -= notify_push.APNS_JWT_MIN_RENEWAL
    notify_push.APNS_KEY.forget_provider_token()
    assert notify_push.APNS_KEY.jwt is None


def test_a_production_token_goes_to_the_production_apns_server(env, monkeypatch):
    database, models, notifications, push, fake, _telegram = env
    monkeypatch.setenv("APP_ENV", "production")
    account_id = _person(database)
    _phone(database, models, push, account_id, platform="ios", token=APNS_TOKEN, environment="production")

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)

    assert fake.apns_sent[0][0] == f"https://api.push.apple.com/3/device/{APNS_TOKEN}"


def test_a_test_token_is_never_used_by_a_production_server(env, monkeypatch):
    database, models, notifications, push, fake, telegram = env
    account_id = _person(database)
    _phone(database, models, push, account_id)  # jeton de test
    monkeypatch.setenv("APP_ENV", "production")

    _quote(database, notifications, account_id)
    notifications.send_due(now=NOW)

    assert fake.fcm_sent == [] and len(telegram.sent) == 1


def test_a_forged_service_account_cannot_send_the_access_token_elsewhere(env, tmp_path, monkeypatch):
    database, models, notifications, push, fake, telegram = env
    from backend.app import notify_push

    account = json.loads(Path(notify_push._setting("FCM_CREDENTIALS_FILE")).read_text())
    account["token_uri"] = "https://attaquant.example/token"
    forged = tmp_path / "faux.json"
    forged.write_text(json.dumps(account))
    monkeypatch.setenv("FCM_CREDENTIALS_FILE", str(forged))

    assert notify_push.FcmTransport().configured() is False
    assert fake.oauth_calls == []


def test_signatures_of_the_providers_are_really_checked(env):
    """Garde-fou du faux serveur : une signature fausse est refusée."""
    _database, _models, _notifications, _push, fake, _telegram = env
    with pytest.raises(InvalidSignature):
        fake.rsa_public.verify(b"x" * 256, b"abc", padding.PKCS1v15(), hashes.SHA256())
