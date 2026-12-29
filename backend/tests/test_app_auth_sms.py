"""Code de connexion par SMS : règles de `app_auth` et de `backend/app/sms.py`,
sans fournisseur réel (aucun n'est encore choisi).

Ce qui est vérifié : sans fournisseur, le SMS n'est pas proposé ; seul un
mobile de la RDC en reçoit ; un compte relié à une messagerie ne s'ouvre jamais
par SMS ; aucun compte ne naît avant un code juste ; la dépense est bornée ;
une panne du fournisseur est dite.
"""

import importlib
import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import nexis_config
from backend.app import app_auth, app_sessions, ledger, models, sms
from backend.tests.test_app_auth import (  # noqa: F401 - fixtures `db` et `code_key`
    DEVICE,
    NOW,
    OTHER_DEVICE,
    PHONE,
    code_key,
    db,
    prove,
    refused,
    verify,
)
from messages import LANGUAGES, get_message
from test_app_sessions import Phone

API = "/api/app/v1"


class FakeProvider:
    name = "faux"
    sent: list = []
    works = True

    def ready(self):
        return True

    def send(self, phone, text):
        if self.works == "crash":
            raise RuntimeError(f"délai dépassé pour {phone}")
        if self.works:
            FakeProvider.sent.append((phone, text))
        return bool(self.works)


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setattr(FakeProvider, "sent", [])
    monkeypatch.setitem(sms.PROVIDERS, "faux", FakeProvider)
    monkeypatch.setenv(sms.PROVIDER_ENV, "faux")
    return FakeProvider


def ask(db, phone=PHONE, device=DEVICE, now=NOW):
    created = app_auth.create_challenge(db, phone=phone, delivery="sms", device_key_thumbprint=device, now=now)
    app_auth.send_sms(db, created)
    return created


def code_in(provider):
    return re.search(r"\b\d{6}\b", provider.sent[-1][1]).group(0)


def test_without_a_provider_sms_is_neither_offered_nor_accepted(db, monkeypatch):
    monkeypatch.delenv(sms.PROVIDER_ENV, raising=False)
    assert "sms" not in app_auth.available_deliveries()
    refused("delivery_unavailable", app_auth.create_challenge, db, phone=PHONE, delivery="sms", device_key_thumbprint=DEVICE)


def test_a_new_person_enters_by_sms_and_the_account_is_born_with_the_right_code(db, provider):
    created = ask(db)
    ((number, text),) = provider.sent
    assert number == PHONE and created.start_token is None
    assert db.query(models.NexisAccount).count() == 0

    verified = verify(db, created, code_in(provider))

    account = db.get(models.NexisAccount, verified.account_id)
    assert account.phone_e164 == PHONE and account.phone_verified_at == NOW
    assert verified.existing_account is False and verified.source_identity_id is None
    # La même personne revient plus tard : le même compte, avec le délai de 72 h.
    again = ask(db, now=NOW + timedelta(minutes=2))
    back = verify(db, again, code_in(provider), now=NOW + timedelta(minutes=2))
    assert back.account_id == verified.account_id and back.existing_account is True


def test_the_sms_code_is_never_stored_nor_shown_in_a_repr(db, provider):
    created = ask(db)
    code = code_in(provider)
    row = db.query(models.LoginChallenge).one()
    assert code not in row.code_hash and code not in repr(created)


def test_a_wrong_sms_code_creates_no_account(db, provider):
    created = ask(db)
    wrong = f"{(int(code_in(provider)) + 1) % 1_000_000:06d}"
    refused("invalid_code", verify, db, created, wrong)
    refused("invalid_code", verify, db, created, code_in(provider), device=OTHER_DEVICE)
    assert db.query(models.NexisAccount).count() == 0


def test_an_account_linked_to_a_messenger_never_opens_by_sms(db, provider):
    """Numéro réattribué par l'opérateur : le nouveau titulaire de la carte SIM
    reçoit bien le SMS, mais aucun code."""
    prove(db, 601, PHONE)
    created = ask(db)
    ((_number, text),) = provider.sent
    assert text == get_message("sms_login_use_messenger", "fr") and not re.search(r"\d{6}", text)
    for guess in ("000000", "123456"):
        refused("invalid_code", verify, db, created, guess)


def test_an_account_linked_to_a_messenger_meanwhile_does_not_open(db, provider):
    created = ask(db)
    code = code_in(provider)
    prove(db, 601, PHONE)
    refused("phone_conflict", verify, db, created, code)
    assert db.query(models.LoginChallenge).one().consumed_at is None


def test_a_person_known_by_sms_is_told_so_by_the_bots(db, provider):
    verify(db, ask(db), code_in(provider))
    by_telegram = app_auth.create_challenge(
        db, phone=PHONE, delivery="telegram", device_key_thumbprint=OTHER_DEVICE, now=NOW + timedelta(minutes=2)
    )
    refused(
        "phone_uses_sms", app_auth.issue_code_for_telegram_contact, db, start_token=by_telegram.start_token,
        telegram_id=601, contact_phone=PHONE, now=NOW + timedelta(minutes=2),
    )
    assert ledger.account_id_for(db, ledger.TELEGRAM, 601) is None


@pytest.mark.parametrize("number", ["+33612345678", "+243120000001", "+2438100000012", "+14155550100"])
def test_a_paid_sms_leaves_only_for_a_congolese_mobile(db, provider, number):
    refused("invalid_phone", app_auth.create_challenge, db, phone=number, delivery="sms", device_key_thumbprint=DEVICE, now=NOW)
    assert provider.sent == []


def test_the_daily_ceiling_stops_every_other_sms(db, provider, monkeypatch):
    monkeypatch.setenv(app_auth.SMS_PER_DAY_ENV, "2")
    for index in range(2):
        ask(db, phone=f"+24381000010{index}", device=f"{index:064x}")
    refused("delivery_unavailable", app_auth.create_challenge, db, phone=PHONE, delivery="sms", device_key_thumbprint=DEVICE, now=NOW)
    assert len(provider.sent) == 2
    assert ask(db, now=NOW + timedelta(hours=24, seconds=1))


@pytest.mark.parametrize("failure", [False, "crash"])
def test_a_provider_failure_is_said_and_logs_neither_number_nor_code(db, provider, monkeypatch, caplog, failure):
    monkeypatch.setattr(provider, "works", failure)
    created = app_auth.create_challenge(db, phone=PHONE, delivery="sms", device_key_thumbprint=DEVICE, now=NOW)
    assert refused("sms_failed", app_auth.send_sms, db, created).http_status == 503
    assert PHONE not in caplog.text and created.sms_code not in caplog.text


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_sms_fits_in_one_paid_message(lang):
    assert sms.fits_one_sms(get_message("sms_login_code", lang, code="123456"))
    assert sms.fits_one_sms(get_message("sms_login_use_messenger", lang))


def test_the_simulation_only_exists_on_the_development_pc(monkeypatch, capsys):
    monkeypatch.setenv(sms.PROVIDER_ENV, "simulation")
    assert sms.configured() and sms.send(PHONE, "essai")
    assert "essai" in capsys.readouterr().out
    monkeypatch.setenv("APP_ENV", "production")
    assert not sms.configured() and not sms.send(PHONE, "essai")
    assert any("NEXIS_SMS_PROVIDER" in problem for problem in nexis_config.problemes("public"))


def test_sms_entry_through_the_public_api(monkeypatch, backend_db_url, provider):
    monkeypatch.setenv("DATABASE_URL", backend_db_url)
    monkeypatch.setenv("BACKEND_API_KEY_TELEGRAM", "test-backend-api-key-not-a-secret")
    database = importlib.reload(importlib.import_module("backend.app.database"))
    importlib.reload(importlib.import_module("backend.app.models"))
    public = importlib.reload(importlib.import_module("backend.app.public"))
    database.init_db()
    client, phone, version = TestClient(public.app), Phone(), {"X-App-Version": "1.2.0"}

    assert "sms" in client.get(f"{API}/config").json()["channels"]
    asked = client.post(
        f"{API}/auth/challenges",
        json={"phone": PHONE, "channel": "sms", "public_key": phone.public_key, "language": "en"},
        headers=version,
    )
    assert asked.status_code == 200, asked.text
    assert "telegram_link" not in asked.json() and "whatsapp_link" not in asked.json()
    code = code_in(provider)
    assert code not in asked.text and provider.sent[-1][1].startswith("NexisHub: your code")
    public_id = asked.json()["public_id"]
    entered = client.post(
        f"{API}/auth/challenges/{public_id}/verify",
        json={
            "code": code, "public_key": phone.public_key, "platform": "ios",
            "signature": phone.sign(app_sessions.login_message(public_id)),
        },
        headers=version,
    )
    assert entered.status_code == 200, entered.text
    me = client.get(f"{API}/me", headers={**version, "Authorization": f"Bearer {entered.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["profile"] is None
