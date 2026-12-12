"""Cloche de l'app : `GET /api/app/v1/me/notifications` et « marquer comme
lu » (backend/app/public.py, backend/app/cloche.py).

Ce qui est vérifié : la personne ne lit et ne marque que ses propres
notifications, par une demande signée par son téléphone ; jamais une alerte
de l'équipe ; les textes sont dans la langue de son compte, sans montant ni
numéro ; la liste se lit par pages, les plus récentes d'abord ; marquer comme
lu deux fois ne change rien.
"""

import re
from datetime import datetime
from urllib.parse import urlencode

from backend.app import app_sessions, evenements
from backend.tests.test_app_public_api import API, bearer, client, env, login  # noqa: F401 - fixtures partagées
from test_app_sessions import Phone

BELL = f"{API}/me/notifications"


class Counter:
    value = 0


def _nonce() -> str:
    Counter.value += 1
    return f"nonce-bell-{Counter.value:06d}-abcdefghijklmnop"


def _headers(tokens, phone, method, path, *, sign_path=None, nonce=None):
    timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
    nonce = nonce or _nonce()
    message = app_sessions.request_message(
        method=method, path=sign_path or path, body=b"", timestamp=timestamp, nonce=nonce, access_token=tokens["access_token"]
    )
    return {
        **bearer(tokens),
        "X-Request-Timestamp": timestamp,
        "X-Request-Nonce": nonce,
        "X-Request-Signature": phone.sign(message),
    }


def bell(client, tokens, phone, **query):
    path = f"{BELL}?{urlencode(query)}" if query else BELL
    return client.get(path, headers=_headers(tokens, phone, "GET", path))


def read(client, tokens, phone, notification_id, *, nonce=None):
    path = f"{BELL}/{notification_id}/read"
    return client.post(path, headers=_headers(tokens, phone, "POST", path, nonce=nonce))


def _account(database, tokens) -> int:
    from backend.app import models

    with database.SessionLocal() as session:
        return session.get(models.Device, tokens["device_id"]).account_id


def _quote_rejected(database, account_id, quote_id, mission_id):
    """Notification d'une personne, comme le backend l'écrit (devis refusé)."""
    from backend.app import notifications

    with database.SessionLocal() as session:
        notifications.enqueue(
            session,
            event_key=f"quote_rejected:{quote_id}",
            account_id=account_id,
            message_key="quote_rejected_provider_notify",
            params={"mission_id": mission_id},
        )
        session.commit()


def _set_language(database, account_id, language):
    from backend.app import models

    with database.SessionLocal() as session:
        session.get(models.NexisAccount, account_id).language = language
        session.commit()


def test_my_notification_is_in_the_bell_in_my_language_without_amounts(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    account_id = _account(database, tokens)
    _set_language(database, account_id, "ln")
    with database.SessionLocal() as session:
        evenements.payout_changed(
            session,
            type("Payout", (), {"status": "succeeded", "id": 9, "account_id": account_id, "amount": 25, "fee": 1, "currency": "USD"})(),
        )
        session.commit()
    _quote_rejected(database, account_id, 1, 42)

    response = bell(client, tokens, phone)

    assert response.status_code == 200, response.text
    body = response.json()
    quote, payout = body["notifications"]
    assert quote["kind"] == "quote_rejected" and quote["mission_id"] == 42 and quote["read"] is False
    assert quote["title"] == "Devis eboyami" and "NXH-0042" in quote["body"]
    assert payout["kind"] == "payout_succeeded" and payout["mission_id"] is None
    # Ni montant, ni devise, ni identifiant de canal.
    assert not re.search(r"\d", payout["title"] + payout["body"])
    assert "USD" not in payout["body"] and "24" not in payout["body"]
    assert body["unread_count"] == 2 and body["next_before"] is None


def test_alerts_of_the_team_never_reach_the_bell(client, env):
    """Même pour un admin : ses alertes restent dans son bot."""
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    from backend.app import models, notifications
    from backend.tests import profils_de_test

    with database.SessionLocal() as session:
        profils_de_test.admin(session, 601)  # le compte du téléphone connecté
        session.commit()
        notifications.enqueue_admins(session, event_key="admin_test:1", params=notifications.admin_text("Alerte"))
        session.commit()
        assert session.query(models.Notification).filter_by(audience="admin").count() == 1

    body = bell(client, tokens, phone).json()

    assert body["notifications"] == [] and body["unread_count"] == 0


def test_media_sent_after_a_request_stays_out_of_the_bell(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    account_id = _account(database, tokens)
    from backend.app import notifications

    with database.SessionLocal() as session:
        notifications.enqueue(
            session,
            event_key="mission_alert_media:7:1",
            account_id=account_id,
            message_key="mission_photo_caption",
            params={"mission_id": 7},
            media={"kind": "photo", "channel": "telegram", "id": "AgAD"},
        )
        session.commit()

    assert bell(client, tokens, phone).json()["notifications"] == []


def test_the_bell_is_read_by_pages_newest_first(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    account_id = _account(database, tokens)
    for number in range(1, 6):
        _quote_rejected(database, account_id, number, number)

    first = bell(client, tokens, phone, limit=2).json()
    second = bell(client, tokens, phone, limit=2, before=first["next_before"]).json()
    last = bell(client, tokens, phone, limit=2, before=second["next_before"]).json()

    assert [item["mission_id"] for item in first["notifications"]] == [5, 4]
    assert [item["mission_id"] for item in second["notifications"]] == [3, 2]
    assert [item["mission_id"] for item in last["notifications"]] == [1]
    assert last["next_before"] is None
    assert bell(client, tokens, phone, limit=500).json()["notifications"].__len__() == 5


def test_marking_as_read_is_idempotent_and_keeps_the_first_reading(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    account_id = _account(database, tokens)
    _quote_rejected(database, account_id, 1, 42)
    [item] = bell(client, tokens, phone).json()["notifications"]

    first = read(client, tokens, phone, item["id"])
    from backend.app import models

    with database.SessionLocal() as session:
        read_at = session.get(models.Notification, item["id"]).read_at
    again = read(client, tokens, phone, item["id"])

    assert first.status_code == 200 and first.json()["notification"]["read"] is True
    assert again.status_code == 200 and again.json()["notification"]["read"] is True
    with database.SessionLocal() as session:
        assert session.get(models.Notification, item["id"]).read_at == read_at
    assert bell(client, tokens, phone).json()["unread_count"] == 0


def test_another_persons_notification_does_not_exist_for_me(client, env):
    database, _ = env
    mine, theirs = Phone(), Phone()
    me = login(client, database, mine)
    other = login(client, database, theirs, telegram_id=602, number="+243810000002")
    _quote_rejected(database, _account(database, other), 1, 42)
    [item] = bell(client, other, theirs).json()["notifications"]

    response = read(client, me, mine, item["id"])
    unknown = read(client, me, mine, 999999)

    assert response.status_code == 404 and response.json()["detail"] == {"code": "notification_not_found"}
    assert unknown.status_code == 404 and unknown.json() == response.json()
    assert bell(client, me, mine).json()["notifications"] == []
    assert bell(client, other, theirs).json()["notifications"][0]["read"] is False


def test_an_alert_of_the_team_cannot_be_marked_by_its_recipient(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    account_id = _account(database, tokens)
    from backend.app import models, notifications

    with database.SessionLocal() as session:
        notifications.enqueue(
            session, event_key="admin_test:2", account_id=account_id, message_key="admin_alert",
            params=notifications.admin_text("x"), audience=notifications.ADMIN,
        )
        session.commit()
        alert_id = session.query(models.Notification.id).filter_by(event_key="admin_test:2").scalar()

    assert read(client, tokens, phone, alert_id).status_code == 404


def test_the_bell_needs_a_signed_request_of_my_phone(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    _quote_rejected(database, _account(database, tokens), 1, 42)

    unsigned = client.get(BELL, headers=bearer(tokens))
    other_phone = client.get(BELL, headers=_headers(tokens, Phone(), "GET", BELL))
    # Signée pour une page, envoyée pour une autre : refusée.
    changed_query = client.get(
        f"{BELL}?limit=50", headers=_headers(tokens, phone, "GET", f"{BELL}?limit=50", sign_path=f"{BELL}?limit=2")
    )
    no_session = client.get(BELL, headers={"X-App-Version": "1.2.0"})

    assert unsigned.status_code == 400 and unsigned.json()["detail"] == {"code": "invalid_timestamp"}
    assert other_phone.status_code == 401 and other_phone.json()["detail"] == {"code": "invalid_signature"}
    assert changed_query.status_code == 401
    assert no_session.status_code == 401


def test_a_bell_request_cannot_be_replayed(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    _quote_rejected(database, _account(database, tokens), 1, 42)
    [item] = bell(client, tokens, phone).json()["notifications"]

    assert read(client, tokens, phone, item["id"], nonce="nonce-bell-replay-0123456789").status_code == 200
    replay = read(client, tokens, phone, item["id"], nonce="nonce-bell-replay-0123456789")

    assert replay.status_code == 409 and replay.json()["detail"] == {"code": "replayed_request"}


def test_a_bad_cursor_is_refused(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)

    assert bell(client, tokens, phone, before=0).status_code == 400
    assert bell(client, tokens, phone, before=2**40).status_code == 400


def test_a_team_alert_written_with_a_person_text_stays_out_of_the_bell(client, env):
    """Le filtre est celui du destinataire (`audience`), pas seulement de la
    clé de message : une alerte de l'équipe n'est jamais montrée."""
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    account_id = _account(database, tokens)
    from backend.app import models, notifications

    with database.SessionLocal() as session:
        notifications.enqueue(
            session, event_key="admin_test:3", account_id=account_id, message_key="quote_rejected_provider_notify",
            params={"mission_id": 42}, audience=notifications.ADMIN,
        )
        session.commit()
        alert_id = session.query(models.Notification.id).filter_by(event_key="admin_test:3").scalar()

    assert bell(client, tokens, phone).json()["notifications"] == []
    assert read(client, tokens, phone, alert_id).status_code == 404
