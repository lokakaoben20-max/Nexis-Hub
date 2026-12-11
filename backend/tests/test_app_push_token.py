"""Jeton de push du téléphone : `PUT` et `DELETE /api/app/v1/me/push-token`
(backend/app/public.py, backend/app/push.py).

Ce qui est vérifié : seul le téléphone connecté, par une demande signée sur
le corps exact, pose ou retire son propre jeton ; un Android ne pose qu'un
jeton FCM et un iPhone qu'un jeton APNs ; un serveur de production refuse un
jeton de test ; un jeton repris par un autre téléphone quitte l'ancien ; la
déconnexion retire le jeton.
"""

import json
from datetime import datetime

from backend.app import app_sessions
from backend.tests.test_app_public_api import API, bearer, client, env, login  # noqa: F401 - fixtures partagées
from test_app_sessions import Phone

PUSH_TOKEN = f"{API}/me/push-token"
FCM_TOKEN = "fcm-" + "a" * 150
APNS_TOKEN = "AB" * 32


class Counter:
    value = 0


def _headers(tokens, phone, method, path, body=b""):
    Counter.value += 1
    timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
    nonce = f"nonce-push-{Counter.value:06d}-abcdefghijklmnop"
    message = app_sessions.request_message(
        method=method, path=path, body=body, timestamp=timestamp, nonce=nonce, access_token=tokens["access_token"]
    )
    return {
        **bearer(tokens),
        "Content-Type": "application/json",
        "X-Request-Timestamp": timestamp,
        "X-Request-Nonce": nonce,
        "X-Request-Signature": phone.sign(message),
    }


def put_token(client, tokens, phone, *, service="fcm", environment="test", token=FCM_TOKEN, signed_body=None):
    body = json.dumps({"service": service, "environment": environment, "token": token}).encode()
    headers = _headers(tokens, phone, "PUT", PUSH_TOKEN, signed_body if signed_body is not None else body)
    return client.put(PUSH_TOKEN, content=body, headers=headers)


def delete_token(client, tokens, phone):
    return client.delete(PUSH_TOKEN, headers=_headers(tokens, phone, "DELETE", PUSH_TOKEN))


def _token_of(database, device_id):
    from backend.app import models

    with database.SessionLocal() as session:
        row = session.query(models.DevicePushToken).filter_by(device_id=device_id).one_or_none()
        return None if row is None else (row.service, row.environment, row.token, row.disabled_at)


def test_my_phone_saves_its_token_and_saving_it_again_changes_nothing(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)

    first = put_token(client, tokens, phone)
    again = put_token(client, tokens, phone)

    assert first.status_code == 200, first.text
    assert again.json() == {"status": "ok", "service": "fcm", "environment": "test"}
    assert _token_of(database, tokens["device_id"]) == ("fcm", "test", FCM_TOKEN, None)


def test_a_new_token_replaces_the_old_one_and_a_disabled_one_comes_back(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    put_token(client, tokens, phone)
    from backend.app import models, push

    with database.SessionLocal() as session:
        push.disable_token(session.query(models.DevicePushToken).one(), "fcm:UNREGISTERED", datetime.utcnow())
        session.commit()

    assert put_token(client, tokens, phone, token=FCM_TOKEN + "b").status_code == 200
    assert _token_of(database, tokens["device_id"]) == ("fcm", "test", FCM_TOKEN + "b", None)


def test_an_iphone_saves_an_apns_token_and_never_an_fcm_one(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone, platform="ios", label="iPhone 15")

    wrong = put_token(client, tokens, phone, service="fcm")
    right = put_token(client, tokens, phone, service="apns", token=APNS_TOKEN)

    assert wrong.status_code == 409 and wrong.json()["detail"]["code"] == "push_service_mismatch"
    assert right.status_code == 200, right.text
    assert _token_of(database, tokens["device_id"]) == ("apns", "test", APNS_TOKEN.lower(), None)


def test_a_production_server_refuses_a_test_token(client, env, monkeypatch):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    monkeypatch.setenv("APP_ENV", "production")

    response = put_token(client, tokens, phone, environment="test")

    assert response.status_code == 409 and response.json()["detail"]["code"] == "push_environment_mismatch"
    assert _token_of(database, tokens["device_id"]) is None


def test_a_malformed_token_is_refused(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone, platform="ios", label="iPhone 15")

    for token in ("pas-hexa" * 8, "AB" * 31, "AB" * 32 + " "):
        response = put_token(client, tokens, phone, service="apns", token=token)
        assert response.status_code == 400 and response.json()["detail"]["code"] == "invalid_push_token", token
    assert put_token(client, tokens, phone, service="apns", token="A" * 600).status_code == 422
    assert _token_of(database, tokens["device_id"]) is None


def test_a_token_taken_by_another_phone_leaves_the_first(client, env):
    """Le même jeton ne réveille qu'un téléphone : celui qui l'a posé en dernier."""
    database, _ = env
    first_phone, second_phone = Phone(), Phone()
    first = login(client, database, first_phone)
    second = login(client, database, second_phone, telegram_id=602, number="+243810000002", label="Tecno")
    put_token(client, first, first_phone)

    assert put_token(client, second, second_phone).status_code == 200
    assert _token_of(database, first["device_id"]) is None
    assert _token_of(database, second["device_id"])[2] == FCM_TOKEN


def test_the_request_must_be_signed_over_the_exact_body(client, env):
    database, _ = env
    phone, other = Phone(), Phone()
    tokens = login(client, database, phone)

    tampered = put_token(client, tokens, phone, signed_body=b'{"service":"fcm","environment":"test","token":"autre"}')
    unsigned = client.put(
        PUSH_TOKEN, json={"service": "fcm", "environment": "test", "token": FCM_TOKEN}, headers=bearer(tokens)
    )
    stranger = put_token(client, tokens, other)

    assert tampered.status_code == 401 and tampered.json()["detail"]["code"] == "invalid_signature"
    assert unsigned.status_code == 400 and unsigned.json()["detail"]["code"] == "invalid_timestamp"
    assert stranger.status_code == 401 and stranger.json()["detail"]["code"] == "invalid_signature"
    assert _token_of(database, tokens["device_id"]) is None


def test_my_phone_removes_its_token_and_signing_out_removes_it_too(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    put_token(client, tokens, phone)

    removed = delete_token(client, tokens, phone)
    again = delete_token(client, tokens, phone)

    assert removed.json() == {"status": "ok", "removed": True} and again.json()["removed"] is False
    assert _token_of(database, tokens["device_id"]) is None

    put_token(client, tokens, phone)
    with database.SessionLocal() as session:
        app_sessions.sign_out(session, app_sessions.authenticate(session, tokens["access_token"]))
        session.commit()
    assert _token_of(database, tokens["device_id"]) is None


def test_an_oversized_body_is_refused_before_anything_is_read(client, env):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    body = json.dumps({"service": "fcm", "environment": "test", "token": FCM_TOKEN, "bourrage": "x" * 4000}).encode()

    response = client.put(PUSH_TOKEN, content=body, headers=_headers(tokens, phone, "PUT", PUSH_TOKEN, body))

    assert response.status_code == 413 and response.json()["detail"]["code"] == "request_too_large"
    assert _token_of(database, tokens["device_id"]) is None


def test_two_phones_saving_the_same_token_at_once_get_a_clean_conflict(client, env, monkeypatch):
    """La base refuse le doublon (index unique) : 409, l'app réessaie."""
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone)
    from sqlalchemy.exc import IntegrityError

    from backend.app import push

    def racing(*_args, **_kwargs):
        raise IntegrityError("INSERT", {}, Exception("uq_device_push_tokens_token"))

    monkeypatch.setattr(push, "save_token", racing)

    response = put_token(client, tokens, phone)

    assert response.status_code == 409 and response.json()["detail"]["code"] == "push_token_conflict"
