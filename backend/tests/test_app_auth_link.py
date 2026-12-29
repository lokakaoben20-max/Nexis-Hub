"""Entrée dans l'app par le lien des bots (décision de Ben du 28/12/2026) :
tests d'attaque et cas normaux de `app_auth` avec `proof="link"`, puis tout le
parcours par l'API publique et les routes des bots.

Ce qui est vérifié : le numéro n'est pas tapé, il vient du canal ; le lien
n'ouvre que le téléphone qui a fait la demande, une fois, pendant 10 minutes ;
transféré, deviné, ou ouvert par un aperçu, il n'ouvre rien ; il n'est nulle
part en clair ; une personne piégée n'ouvre pas son compte à un autre ; les
versions de l'app qui tapent un code continuent comme avant.
"""

import importlib
import re
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from backend.app import app_auth, app_sessions, ledger, models
from backend.tests.test_app_auth_whatsapp import (  # noqa: F401 - fixtures `db` et `backend`
    BSUID,
    DEVICE,
    NOW,
    OTHER_BSUID,
    PHONE,
    TELEGRAM_KEY,
    app_login,
    backend,
    db,
    refused,
    whatsapp_client,
    write,
)
from test_app_sessions import Phone

BASE = "https://app.nexishub.test"
OTHER_DEVICE = "b" * 64
API = "/api/app/v1"
VERSION = {"X-App-Version": "1.2.0"}


@pytest.fixture(autouse=True)
def link_url(monkeypatch):
    monkeypatch.setenv(app_auth.LINK_URL_ENV, BASE + "/")


def ask(db, device=DEVICE, now=NOW, delivery="whatsapp", **kwargs):
    return app_auth.create_challenge(db, delivery=delivery, proof="link", device_key_thumbprint=device, now=now, **kwargs)


def enter(db, created, token, device=DEVICE, now=NOW):
    return app_auth.verify_link(db, public_id=created.public_id, link_token=token, device_key_thumbprint=device, now=now)


def stored(db, created):
    return db.query(models.LoginChallenge).filter_by(public_id=created.public_id).one()


# --- Le cas normal ---------------------------------------------------------------


def test_a_new_person_enters_without_typing_a_number(db):
    created = ask(db)
    assert stored(db, created).phone_e164 is None and stored(db, created).link_hash is None

    issued = write(db, created)

    assert issued.code is None and len(issued.link_token) == 32
    row = stored(db, created)
    assert row.phone_e164 == PHONE and row.code_hash is None
    entered = enter(db, created, issued.link_token)
    account = db.get(models.NexisAccount, entered.account_id)
    assert entered.existing_account is False and entered.phone == PHONE == account.phone_e164
    assert entered.account_id == ledger.account_id_for(db, ledger.WHATSAPP, BSUID)


def test_a_known_client_enters_its_own_account_and_keeps_the_money_delay(db):
    account_id = whatsapp_client(db)
    created = ask(db)
    entered = enter(db, created, write(db, created).link_token)
    assert entered.account_id == account_id and entered.existing_account is True


def test_telegram_gives_a_link_too(db):
    created = ask(db, delivery="telegram")
    issued = app_auth.issue_code_for_telegram_contact(
        db, start_token=created.start_token, telegram_id=601, contact_phone="243810000009", now=NOW
    )
    entered = enter(db, created, issued.link_token)
    assert entered.account_id == ledger.account_id_for(db, ledger.TELEGRAM, 601) and entered.phone == PHONE


def test_the_link_hides_its_token_from_every_server():
    link = app_auth.login_link("t" * 32, "ln")
    url = urlparse(link)
    assert (url.scheme, url.netloc, url.path) == ("https", "app.nexishub.test", "/entrer")
    assert url.fragment == "t" * 32 and "t" * 32 not in url.query and parse_qs(url.query) == {"l": ["ln"]}


# --- Attaques --------------------------------------------------------------------


def test_a_forwarded_link_opens_nothing_on_another_phone(db):
    created = ask(db)
    token = write(db, created).link_token
    assert refused(lambda: enter(db, created, token, device=OTHER_DEVICE)).code == "login_link_invalid"
    # Et il sert encore au bon téléphone.
    assert enter(db, created, token).account_id


def test_the_request_of_a_stranger_sent_by_a_victim_gives_the_stranger_nothing(db):
    """L'inconnu fait une demande sur son téléphone et fait envoyer le message
    préparé par sa victime. Le lien arrive chez la victime ; son téléphone à
    elle n'a pas fait la demande, et l'inconnu ne connaît pas le lien."""
    victim_account = whatsapp_client(db)
    strangers = ask(db, device=OTHER_DEVICE)
    token = write(db, strangers).link_token
    assert refused(lambda: enter(db, strangers, token, device=DEVICE)).code == "login_link_invalid"
    assert refused(lambda: enter(db, strangers, "x" * 32, device=OTHER_DEVICE)).code == "login_link_invalid"
    assert db.query(models.Device).count() == 0 and victim_account


def test_a_link_serves_once(db):
    created = ask(db)
    token = write(db, created).link_token
    enter(db, created, token)
    assert refused(lambda: enter(db, created, token)).code == "login_link_invalid"
    assert refused(lambda: write(db, created)).code == "link_invalid"


def test_a_link_lasts_ten_minutes_from_the_moment_the_bot_sends_it(db):
    created = ask(db)
    sent_at = NOW + timedelta(minutes=9)
    token = write(db, created, now=sent_at).link_token
    late = refused(lambda: enter(db, created, token, now=sent_at + timedelta(minutes=10)))
    assert late.code == "login_link_expired"
    assert enter(db, created, token, now=sent_at + timedelta(minutes=9, seconds=59)).account_id


def test_five_wrong_links_close_the_request_but_never_the_number(db):
    created = ask(db)
    token = write(db, created).link_token
    for _ in range(models.MAX_CODE_ATTEMPTS):
        assert refused(lambda: enter(db, created, "x" * 32)).code == "login_link_invalid"
    assert refused(lambda: enter(db, created, token)).code == "login_link_invalid"
    assert db.query(models.LoginFailure).count() == 0
    again = ask(db, now=NOW + timedelta(seconds=1))
    assert enter(db, again, write(db, again).link_token).account_id


def test_wrong_codes_on_a_number_do_not_close_the_link_door(db):
    """Quelqu'un tape des codes faux pour le numéro d'un autre : la personne
    entre quand même par son lien."""
    for minute in range(app_auth.PHONE_MAX_FAILURES):
        db.add(models.LoginFailure(phone_e164=PHONE, failed_at=NOW - timedelta(minutes=minute)))
    db.commit()
    created = ask(db)
    assert enter(db, created, write(db, created).link_token).account_id


@pytest.mark.parametrize("token", ["", None, "court", "x" * 33, "é" * 32])
def test_malformed_links_are_wrong_links(db, token):
    created = ask(db)
    write(db, created)
    assert refused(lambda: enter(db, created, token)).code == "login_link_invalid"


def test_no_link_works_before_the_bot_sent_one(db):
    created = ask(db)
    assert refused(lambda: enter(db, created, created.start_token)).code == "login_link_invalid"


def test_a_code_never_opens_a_link_request_nor_a_link_a_code_request(db):
    by_link = ask(db)
    write(db, by_link)
    error = refused(
        lambda: app_auth.verify_code(db, public_id=by_link.public_id, code="000000", device_key_thumbprint=DEVICE, now=NOW)
    )
    assert error.code == "invalid_code" and stored(db, by_link).attempts == 0
    by_code = app_auth.create_challenge(
        db, phone="+243810000010", delivery="whatsapp", device_key_thumbprint=OTHER_DEVICE, now=NOW
    )
    assert refused(lambda: enter(db, by_code, "x" * 32, device=OTHER_DEVICE)).code == "login_link_invalid"


def test_a_reassigned_number_does_not_open_the_former_owners_account_by_link(db):
    whatsapp_client(db)
    created = ask(db)
    assert refused(lambda: write(db, created, bsuid=OTHER_BSUID)).code == "phone_conflict"
    assert stored(db, created).link_hash is None and stored(db, created).phone_e164 is None


def test_a_hidden_number_gets_no_link(db):
    created = ask(db)
    assert refused(lambda: write(db, created, phone=None)).code == "phone_hidden"


def test_a_suspended_whatsapp_makes_its_link_useless(db):
    created = ask(db)
    token = write(db, created).link_token
    ledger.channel_identity(db, ledger.WHATSAPP, BSUID).suspended_at = NOW
    db.commit()
    assert refused(lambda: enter(db, created, token)).code == "login_link_invalid"


def test_requests_for_a_link_are_limited_by_phone_device_and_network(db, monkeypatch):
    for index in range(app_auth.LINK_DEVICE_PER_HOUR):
        ask(db, now=NOW + timedelta(seconds=index))
    assert refused(lambda: ask(db, now=NOW + timedelta(minutes=1))).code == "rate_limited"
    # Un autre téléphone n'est pas gêné, puis l'adresse réseau a sa limite.
    for index in range(app_auth.IP_PER_HOUR):
        ask(db, device=f"{index:064x}", ip_hash="i" * 64)
    assert refused(lambda: ask(db, device="f" * 64, ip_hash="i" * 64)).code == "rate_limited"


def test_one_number_gets_a_limited_count_of_links_an_hour(db, monkeypatch):
    monkeypatch.setattr(app_auth, "LINK_PER_PHONE_HOUR", 2)
    for index in range(2):
        write(db, ask(db, device=f"{index:064x}"))
    assert refused(lambda: write(db, ask(db, device="e" * 64))).code == "rate_limited"
    assert write(db, ask(db, device="d" * 64), now=NOW + timedelta(minutes=5), phone="+243810000011", bsuid=OTHER_BSUID).link_token


# --- Réglage -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "value", ["", "http://app.nexishub.test", "app.nexishub.test", "https://x.test/?a=1", "https://u:p@x.test", "https://"]
)
def test_without_a_sound_public_address_no_link_is_offered(db, monkeypatch, value):
    monkeypatch.setenv(app_auth.LINK_URL_ENV, value)
    assert app_auth.link_deliveries() == ()
    assert refused(lambda: ask(db)).code == "delivery_unavailable"


def test_the_address_removed_between_the_request_and_the_message_consumes_nothing(db, monkeypatch):
    created = ask(db)
    monkeypatch.delenv(app_auth.LINK_URL_ENV)
    assert refused(lambda: write(db, created)).code == "auth_not_configured"
    db.rollback()
    monkeypatch.setenv(app_auth.LINK_URL_ENV, BASE)
    assert write(db, created).link_token


def test_a_local_address_is_accepted_on_the_development_pc_only(monkeypatch):
    monkeypatch.setenv(app_auth.LINK_URL_ENV, "http://localhost:8004")
    assert app_auth.link_base() == "http://localhost:8004"
    monkeypatch.setenv("APP_ENV", "production")
    assert app_auth.link_base() is None


# --- Routes des bots -----------------------------------------------------------------


def test_the_backend_sends_the_link_under_a_button_and_never_returns_or_keeps_it(backend):
    client, database, reloaded, meta = backend
    with database.SessionLocal() as session:
        created = ask(session, now=datetime.utcnow())

    key = "wamid.app-link-0001"
    response = app_login(client, created.start_token, key=key)

    assert response.status_code == 200, response.text
    assert response.json()["sent"] is True
    (message,) = meta.sent
    assert message.recipient == BSUID and message.to is None and message.kind == "cta_url"
    parameters = message.body["interactive"]["action"]["parameters"]
    assert parameters["display_text"] == "Enter NexisHub"
    token = urlparse(parameters["url"]).fragment
    assert parameters["url"].startswith(f"{BASE}/entrer?l=en#") and len(token) == 32
    assert "Do not forward this link" in message.body["interactive"]["body"]["text"]
    assert token not in response.text
    with database.SessionLocal() as session:
        kept = [
            repr({column: getattr(row, column) for column in row.__table__.columns.keys()})
            for table in (reloaded.IdempotencyKey, reloaded.LoginChallenge, reloaded.AuthEvent)
            for row in session.query(table)
        ]
        assert kept and not any(token in row for row in kept)
        assert enter(session, created, token, now=datetime.utcnow()).phone == PHONE

    replay = app_login(client, created.start_token, key=key)
    assert replay.status_code == 200 and token not in replay.text and len(meta.sent) == 1


def test_the_telegram_route_returns_the_link_in_the_persons_language(backend):
    client, database, _reloaded, _meta = backend
    with database.SessionLocal() as session:
        created = ask(session, now=datetime.utcnow(), delivery="telegram")
    response = client.post(
        "/api/bot/app-login/telegram-contact",
        json={"start_token": created.start_token, "phone": PHONE, "language": "ln"},
        headers={"X-API-Key": TELEGRAM_KEY, "X-Actor-Channel": "telegram", "X-Actor-Id": "601"},
    )
    assert response.status_code == 200, response.text
    assert "code" not in response.json()
    assert response.json()["link"].startswith(f"{BASE}/entrer?l=ln#")


def test_neither_the_link_nor_its_token_shows_in_a_repr(db):
    created = ask(db)
    issued = write(db, created)
    assert issued.link_token not in repr(issued) and created.start_token not in repr(created)


# --- API publique, de bout en bout ------------------------------------------------------


@pytest.fixture
def public(backend):  # noqa: F811
    _client, database, _reloaded, meta = backend
    module = importlib.reload(importlib.import_module("backend.app.public"))
    return TestClient(module.app), _client, database, meta


def _verify(client, phone, public_id, **proof):
    return client.post(
        f"{API}/auth/challenges/{public_id}/verify",
        json={
            **proof,
            "public_key": phone.public_key,
            "signature": phone.sign(app_sessions.login_message(public_id)),
            "platform": "android",
            "label": "Samsung A54",
        },
        headers=VERSION,
    )


def test_whatsapp_entry_end_to_end_without_a_typed_number(public, monkeypatch):
    monkeypatch.setenv("NEXIS_BOT_USERNAME", "NexisHubTestBot")
    client, bots, _database, meta = public
    phone, thief = Phone(), Phone()

    config = client.get(f"{API}/config").json()
    assert config["link_channels"] == ["telegram", "whatsapp"]
    asked = client.post(
        f"{API}/auth/challenges",
        json={"channel": "whatsapp", "proof": "link", "public_key": phone.public_key, "language": "fr"},
        headers=VERSION,
    )
    assert asked.status_code == 200, asked.text
    body = asked.json()
    assert body["proof"] == "link"
    (prefill,) = parse_qs(urlparse(body["whatsapp_link"]).query)["text"]
    start = re.search(r"app_([A-Za-z0-9_-]{32})$", prefill).group(1)
    assert app_login(bots, start, language="fr").json()["sent"] is True
    token = urlparse(meta.sent[-1].body["interactive"]["action"]["parameters"]["url"]).fragment

    # Le téléphone d'un autre, avec le lien et même le numéro de la demande.
    stolen = _verify(client, thief, body["public_id"], link=token)
    assert stolen.status_code == 400 and stolen.json()["detail"] == {"code": "login_link_invalid"}

    entered = _verify(client, phone, body["public_id"], link=token)
    assert entered.status_code == 200, entered.text
    assert entered.json()["phone"] == PHONE
    me = client.get(f"{API}/me", headers={**VERSION, "Authorization": f"Bearer {entered.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["profile"] is None and me.json()["phone_masked"] == "+243•••••09"
    assert _verify(client, phone, body["public_id"], link=token).status_code == 400


@pytest.mark.parametrize("proof", [{}, {"code": "123456", "link": "x" * 32}])
def test_a_verification_carries_a_code_or_a_link_never_both(public, proof):
    response = _verify(public[0], Phone(), "0" * 32, **proof)
    assert response.status_code == 422 and response.json()["detail"] == {"code": "invalid_request"}


def test_an_older_app_still_types_its_number_and_its_code(public):
    """Les versions déjà chez les testeurs n'envoient ni `proof` ni `link`."""
    client, bots, _database, meta = public
    phone = Phone()
    asked = client.post(
        f"{API}/auth/challenges",
        json={"phone": PHONE, "channel": "whatsapp", "public_key": phone.public_key, "language": "fr"},
        headers=VERSION,
    )
    assert asked.status_code == 200, asked.text
    start = parse_qs(urlparse(asked.json()["whatsapp_link"]).query)["text"][0].rsplit("app_", 1)[1]
    assert app_login(bots, start, language="fr").json()["sent"] is True
    code = re.search(r"\*(\d{6})\*", meta.sent[-1].text).group(1)
    assert _verify(client, phone, asked.json()["public_id"], code=code).status_code == 200


def test_an_older_app_without_a_number_is_refused(public):
    response = public[0].post(
        f"{API}/auth/challenges", json={"channel": "whatsapp", "public_key": Phone().public_key}, headers=VERSION
    )
    assert response.status_code == 400 and response.json()["detail"] == {"code": "invalid_phone"}
