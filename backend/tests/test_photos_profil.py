"""Photo de profil d'une personne (backend/app/photos_profil.py) : envoyée
depuis l'app, chiffrée, nettoyée de ses métadonnées ; celle d'un prestataire
est comparée à sa pièce par un vérificateur, exigée pour l'activer, et
montrée au client à l'arrivée. Décisions de Ben du 27/12/2026."""

from datetime import datetime, timedelta
from itertools import count

import httpx
import pytest

from backend.app import fichiers, identite, models, notifications, notify, photos_profil, profils
from backend.tests import boite_envoi, profils_de_test
from backend.tests.identite_fichiers_de_test import GPS_MARK, jpeg, mp4
from backend.tests.test_app_admin_api import ADMIN_TELEGRAM_ID, admin  # noqa: F401 (fixtures)
from backend.tests.test_app_public_api import API, Phone, alerts, bearer, client, env, login  # noqa: F401
from backend.tests.test_console import CONSOLE, WRITE, browser, connect, qr  # noqa: F401 (fixtures)

PERSON = 711
CLIENT = 712
_nonces = count()


@pytest.fixture(autouse=True)
def coffres(tmp_path, monkeypatch):
    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())
    monkeypatch.setenv("IDENTITY_FILES_DIR", str(tmp_path / "identite"))
    monkeypatch.setenv("IDENTITY_FILES_ENCRYPTION_KEY", fichiers.new_key())


def signed(client, tokens, phone, method, path, body=b""):
    from backend.tests.test_app_public_api import app_sessions  # noqa: PLC0415

    timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
    value = f"nonce-photo-{next(_nonces):020d}"
    message = app_sessions.request_message(
        method=method, path=path, body=body, timestamp=timestamp, nonce=value, access_token=tokens["access_token"]
    )
    headers = {
        **bearer(tokens),
        "Content-Type": "image/jpeg",
        "X-Request-Timestamp": timestamp,
        "X-Request-Nonce": value,
        "X-Request-Signature": phone.sign(message),
    }
    return client.request(method, path, content=body, headers=headers)


def account(database, telegram_id):
    from backend.app import ledger

    with database.SessionLocal() as session:
        return ledger.account_id_for(session, ledger.TELEGRAM, telegram_id)


def put_photo(client, tokens, phone, data=None):
    return signed(client, tokens, phone, "PUT", f"{API}/me/profile-photo", jpeg() if data is None else data)


def person(client, database, telegram_id=PERSON, *, provider=False, identity=False):
    phone = Phone()
    tokens = login(client, database, phone, telegram_id=telegram_id, number=f"+24382{telegram_id:07d}")
    with database.SessionLocal() as session:
        if provider:
            profils_de_test.provider(session, telegram_id, "Jean Mukendi", verified=False)
        else:
            profils_de_test.client(session, telegram_id, first_name="Grâce")
        if identity:
            profils_de_test.identite_acceptee(session, account(database, telegram_id), photo=False)
        session.commit()
    tokens["account"] = account(database, telegram_id)
    return tokens, phone


def reviewer(database, telegram_id=ADMIN_TELEGRAM_ID):
    with database.SessionLocal() as session:
        identite.grant_reviewer(session, telegram_id, "vérificatrice désignée")


def decide(browser, photo_id, body):
    return browser.post(f"{CONSOLE}/profile-photos/{photo_id}/decision", json=body, headers=WRITE)


def rows(database, telegram_id=PERSON):
    with database.SessionLocal() as session:
        account_id = session.query(models.ChannelIdentity).filter_by(channel="telegram", external_id=str(telegram_id)).one().account_id
        return [
            (row.status, row.end_reason)
            for row in session.query(models.ProfilePhoto).filter_by(account_id=account_id).order_by(models.ProfilePhoto.id)
        ]


# --- Client ---------------------------------------------------------------------------


def test_a_client_sets_sees_replaces_and_removes_their_photo(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    assert client.get(f"{API}/me", headers=bearer(tokens)).json()["profile_photo"] is None
    assert client.get(f"{API}/me/profile-photo", headers=bearer(tokens)).status_code == 404

    sent = put_photo(client, tokens, phone, jpeg(trailing=GPS_MARK))
    assert sent.status_code == 200, sent.text
    shown = sent.json()["profile_photo"]
    assert shown["photo"]["status"] == "unchecked" and shown["rejected"] is None
    image = client.get(f"{API}/me/profile-photo", headers=bearer(tokens))
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg"
    assert image.headers["cache-control"] == "private, no-store"
    assert GPS_MARK not in image.content and b"Exif" not in image.content, "jamais la position du téléphone"
    with database.SessionLocal() as session:
        stored = session.get(models.StoredFile, session.query(models.ProfilePhoto).one().file_id)
        assert stored.purpose == "profile_photo"
        on_disk = fichiers._path(stored.id).read_bytes()
        assert b"JFIF" not in on_disk, "chiffrée sur le disque"

    assert put_photo(client, tokens, phone).status_code == 200
    assert rows(database) == [("unchecked", "replaced"), ("unchecked", None)]
    removed = signed(client, tokens, phone, "DELETE", f"{API}/me/profile-photo")
    assert removed.status_code == 200 and removed.json()["profile_photo"] is None
    assert rows(database) == [("unchecked", "replaced"), ("unchecked", "removed")]
    assert client.get(f"{API}/me/profile-photo", headers=bearer(tokens)).status_code == 404

    with database.SessionLocal() as session:
        assert photos_profil.purge(session) == 2
        assert photos_profil.purge(session) == 0, "idempotente"
        assert all(row.deleted_at is not None for row in session.query(models.StoredFile).filter_by(purpose="profile_photo"))


@pytest.mark.parametrize(
    "data,status,code",
    [
        (b"", 400, "empty_file"),
        (b"\x89PNG\r\n\x1a\n" + bytes(40), 415, "unsupported_file_type"),
        (mp4(), 415, "unsupported_file_type"),
        (jpeg(width=100, height=80), 422, "image_size_invalid"),
    ],
)
def test_anything_but_a_proper_jpeg_is_refused_and_nothing_is_kept(client, env, alerts, data, status, code):
    database, _ = env
    tokens, phone = person(client, database)
    response = put_photo(client, tokens, phone, data)
    assert response.status_code == status and response.json()["detail"] == {"code": code}
    with database.SessionLocal() as session:
        assert session.query(models.ProfilePhoto).count() == 0
        assert session.query(models.StoredFile).filter_by(purpose="profile_photo").count() == 0


def test_a_photo_too_large_is_refused_before_being_read(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    response = put_photo(client, tokens, phone, b"\xff\xd8" + bytes(photos_profil.MAX_BYTES))
    assert response.status_code == 413 and response.json()["detail"] == {"code": "file_too_large"}


def test_an_unsigned_or_replayed_photo_is_refused(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    unsigned = client.put(f"{API}/me/profile-photo", content=jpeg(), headers=bearer(tokens))
    assert unsigned.status_code == 400 and unsigned.json()["detail"] == {"code": "invalid_timestamp"}
    other = Phone()
    stolen = signed(client, tokens, other, "PUT", f"{API}/me/profile-photo", jpeg())
    assert stolen.status_code == 401, "la signature d'un autre téléphone ne vaut rien"
    with database.SessionLocal() as session:
        assert session.query(models.ProfilePhoto).count() == 0

    first = put_photo(client, tokens, phone)
    assert first.status_code == 200
    request = first.request
    replayed = client.put(request.url, content=request.content, headers=request.headers)
    assert replayed.status_code == 409 and replayed.json()["detail"] == {"code": "replayed_request"}
    assert rows(database) == [("unchecked", None)]


def test_at_most_ten_photos_a_day(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    for _ in range(photos_profil.MAX_PER_DAY):
        assert put_photo(client, tokens, phone).status_code == 200
    refused = put_photo(client, tokens, phone)
    assert refused.status_code == 429 and refused.json()["detail"] == {"code": "too_many_files"}


# --- Prestataire ----------------------------------------------------------------------


def test_a_provider_is_activated_only_with_a_photo_compared_to_their_document(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = person(client, database, provider=True, identity=True)
    with database.SessionLocal() as session:
        with pytest.raises(profils.ProfileRefused) as refused:
            profils.verify_provider(session, tokens["account"])
        assert refused.value.code == "photo_not_verified"

    sent = put_photo(client, tokens, phone)
    assert sent.json()["profile_photo"]["photo"]["status"] == "pending"
    removal = signed(client, tokens, phone, "DELETE", f"{API}/me/profile-photo")
    assert removal.status_code == 409 and removal.json()["detail"] == {"code": "provider_photo_required"}
    with database.SessionLocal() as session:
        [alert] = boite_envoi.messages(session, event_prefix="admin_profile_photo_pending:")
        photo_id = session.query(models.ProfilePhoto).one().id

    connect(client, browser, env, admin, qr)
    assert browser.get(f"{CONSOLE}/profile-photos").status_code == 403, "rôle de vérificateur exigé"
    assert browser.get(f"{CONSOLE}/profile-photos/{photo_id}/file").status_code == 403
    assert browser.get(f"{CONSOLE}/team-summary").json()["waiting"]["profile_photos"] == 1
    reviewer(database)
    [listed] = browser.get(f"{CONSOLE}/profile-photos").json()["photos"]
    assert (listed["person_name"], listed["identity_verified"], listed["is_provider"]) == ("Jean Mukendi", True, True)
    image = browser.get(f"{CONSOLE}/profile-photos/{photo_id}/file")
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg"

    assert decide(browser, photo_id, {"action": "approve"}).status_code == 200
    assert decide(browser, photo_id, {"action": "approve"}).status_code == 200, "rejouée"
    assert decide(browser, photo_id, {"action": "reject", "reason_code": "unclear"}).status_code == 409
    with database.SessionLocal() as session:
        assert photos_profil.photo_verifiee(session, tokens["account"])
        assert session.query(models.Notification).filter_by(message_key="profile_photo_approved").count() == 1
        assert profils.is_verified(profils.verify_provider(session, tokens["account"]))
        session.commit()


def test_a_new_photo_waits_while_clients_still_see_the_accepted_one(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = person(client, database, provider=True, identity=True)
    reviewer(database)
    connect(client, browser, env, admin, qr)
    first = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["id"]
    assert decide(browser, first, {"action": "approve"}).status_code == 200

    second = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]
    assert second["status"] == "pending"
    with database.SessionLocal() as session:
        assert photos_profil.verified(session, tokens["account"]).id == first
    third = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["id"]
    assert rows(database) == [("approved", None), ("pending", "replaced"), ("pending", None)]

    missing = decide(browser, third, {"action": "reject"})
    assert missing.status_code == 422 and missing.json()["detail"] == {"code": "reason_required"}
    assert decide(browser, third, {"action": "reject", "reason_code": "face_mismatch"}).status_code == 200
    state = client.get(f"{API}/me", headers=bearer(tokens)).json()["profile_photo"]
    assert state["photo"]["id"] == first and state["rejected"]["reason_code"] == "face_mismatch"
    with database.SessionLocal() as session:
        assert photos_profil.verified(session, tokens["account"]).id == first, "un refus ne retire pas la photo acceptée"
        assert session.query(models.Notification).filter_by(message_key="profile_photo_rejected").count() == 1

    fourth = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["id"]
    assert decide(browser, fourth, {"action": "approve"}).status_code == 200
    assert rows(database)[0] == ("approved", "replaced")
    with database.SessionLocal() as session:
        assert photos_profil.verified(session, tokens["account"]).id == fourth


def test_a_photo_is_compared_only_once_the_identity_is_accepted(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = person(client, database, provider=True)
    photo_id = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["id"]
    with database.SessionLocal() as session:
        assert boite_envoi.messages(session, event_prefix="admin_profile_photo_pending:") == [], "rien à comparer encore"
    reviewer(database)
    connect(client, browser, env, admin, qr)
    refused = decide(browser, photo_id, {"action": "approve"})
    assert refused.status_code == 409 and refused.json()["detail"] == {"code": "identity_not_verified"}


def test_a_reviewer_never_decides_their_own_photo(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    with database.SessionLocal() as session:
        profils_de_test.provider(session, ADMIN_TELEGRAM_ID, "Admin Prestataire", verified=False)
        profils_de_test.identite_acceptee(session, account(database, ADMIN_TELEGRAM_ID), photo=False)
        session.commit()
    photo_id = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["id"]
    reviewer(database)
    connect(client, browser, env, admin, qr)
    refused = decide(browser, photo_id, {"action": "approve"})
    assert refused.status_code == 403 and refused.json()["detail"] == {"code": "reviewer_is_subject"}


def test_becoming_a_provider_puts_the_photo_under_review(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    assert put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["status"] == "unchecked"
    with database.SessionLocal() as session:
        profils_de_test.provider(session, PERSON, "Grâce Mbala", verified=False)
    assert rows(database) == [("pending", None)]


def test_a_withdrawn_identity_ends_the_accepted_photo(env):
    database, _ = env
    with database.SessionLocal() as session:
        account_id = profils_de_test.provider(session, PERSON, "Jean Mukendi").account_id
        assert photos_profil.photo_verifiee(session, account_id)
        photos_profil.identity_revoked(session, account_id, datetime.utcnow())
        session.commit()
        assert not photos_profil.photo_verifiee(session, account_id)
        profils.set_suspended(session, account_id, suspended=True)
        with pytest.raises(profils.ProfileRefused) as refused:
            profils.set_suspended(session, account_id, suspended=False)
        assert refused.value.code == "photo_not_verified", "rétablir exige aussi la photo"


# --- À l'arrivée ----------------------------------------------------------------------


def _mission(database, client_account, provider_account):
    with database.SessionLocal() as session:
        mission = models.BotMission(
            client_account_id=client_account, provider_account_id=provider_account,
            service="service_plomberie", commune="Gombe", currency="USD", urgent=False, status="confirmed",
        )
        session.add(mission)
        session.commit()
        return mission.mission_id


def test_only_the_client_of_the_mission_sees_the_provider_photo(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = person(client, database, provider=True, identity=True)
    reviewer(database)
    connect(client, browser, env, admin, qr)
    photo_id = put_photo(client, tokens, phone).json()["profile_photo"]["photo"]["id"]
    customer, _ = person(client, database, CLIENT)
    stranger, _ = person(client, database, CLIENT + 1)
    mission_id = _mission(database, customer["account"], tokens["account"])
    path = f"{API}/missions/{mission_id}/provider-photo"

    assert client.get(path, headers=bearer(customer)).status_code == 404, "pas encore acceptée"
    assert decide(browser, photo_id, {"action": "approve"}).status_code == 200
    seen = client.get(path, headers=bearer(customer))
    assert seen.status_code == 200 and seen.headers["content-type"] == "image/jpeg"
    assert client.get(path, headers=bearer(stranger)).json()["detail"] == {"code": "mission_not_found"}
    assert client.get(f"{API}/missions/999999/provider-photo", headers=bearer(customer)).status_code == 404


def test_telegram_receives_the_stored_photo_as_a_file(env, monkeypatch):
    database, _ = env
    monkeypatch.setattr(notify, "BOT_TOKEN", "123:test")
    data = jpeg()
    with database.SessionLocal() as session:
        account_id = profils_de_test.client(session, CLIENT)
        stored = fichiers.write_new(session, account_id, "profile_photo", "image/jpeg", data)
        session.commit()
        calls = []

        def post(url, **kwargs):
            calls.append((url, kwargs))
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 5}})

        monkeypatch.setattr(notify.httpx, "post", post)
        media = {"kind": "photo", "channel": notifications.STORED, "id": stored.id, "optional": True}
        outcome = notify.TelegramTransport()._send_stored_photo(session, "42", media, "Il est là ?", {"inline_keyboard": []})

    assert outcome.kind == "sent"
    [(url, sent)] = calls
    assert url.endswith("/sendPhoto") and sent["files"]["photo"] == ("photo.jpg", data, "image/jpeg")
    assert sent["data"]["caption"] == "Il est là ?" and sent["data"]["reply_markup"] == '{"inline_keyboard": []}'


def test_an_unreadable_stored_photo_leaves_the_text_alone(env, monkeypatch):
    database, _ = env
    monkeypatch.setattr(notify, "BOT_TOKEN", "123:test")
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 6}})

    monkeypatch.setattr(notify.httpx, "post", post)
    with database.SessionLocal() as session:
        media = {"kind": "photo", "channel": notifications.STORED, "id": "absent", "optional": True}
        outcome = notify.TelegramTransport()._send_stored_photo(session, "42", media, "Il est là ?", None)
    assert outcome.kind == "sent"
    [(url, sent)] = calls
    assert url.endswith("/sendMessage") and sent["json"]["text"] == "Il est là ?"


def test_a_stored_photo_is_never_read_once_erased(env):
    database, _ = env
    with database.SessionLocal() as session:
        account_id = profils_de_test.client(session, CLIENT)
        stored = fichiers.write_new(session, account_id, "profile_photo", "image/jpeg", jpeg())
        session.commit()
        assert notifications.stored_photo(session, stored.id) is not None
        fichiers.erase(stored, datetime.utcnow() - timedelta(seconds=1))
        session.commit()
        assert notifications.stored_photo(session, stored.id) is None
