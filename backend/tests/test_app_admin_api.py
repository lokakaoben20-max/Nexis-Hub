"""Décisions d'argent des admins depuis l'application (backend/app/public.py,
section Admin) : demandes signées par le téléphone, rôle admin relu en base,
téléphone vérifié et sorti de son délai pour toute décision qui fait bouger de
l'argent. Décision de Ben du 12/12/2026 : ces décisions ne se prennent plus
qu'ici."""

from datetime import datetime, timedelta

import pytest

from backend.app import admins, app_sessions, ledger, mobile_money
from backend.tests import profils_de_test
from backend.tests.test_app_public_api import (  # noqa: F401 (fixtures)
    API,
    Phone,
    alerts,
    attest,
    bearer,
    client,
    env,
    login,
    signed_post,
)

ADMIN_TELEGRAM_ID = 601
OTHER_TELEGRAM_ID = 602
PROVIDER_TELEGRAM_ID = 7
PAYOUTS = f"{API}/admin/payouts"
SWITCHES = f"{API}/admin/money-switches"
_nonces = iter(range(10**6))


def nonce():
    return f"nonce-admin-{next(_nonces):020d}"


def signed_get(client, tokens, phone, path):
    value = nonce()
    timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
    message = app_sessions.request_message(
        method="GET", path=path, body=b"", timestamp=timestamp, nonce=value, access_token=tokens["access_token"]
    )
    headers = {
        **bearer(tokens),
        "X-Request-Timestamp": timestamp,
        "X-Request-Nonce": value,
        "X-Request-Signature": phone.sign(message),
    }
    return client.get(path, headers=headers)


def post(client, tokens, phone, path, body=b""):
    return signed_post(client, tokens, phone, path, body, nonce=nonce())


def _account(database, telegram_id):
    with database.SessionLocal() as session:
        return ledger.account_id_for(session, ledger.TELEGRAM, telegram_id)


def grant_admin(database, telegram_id=ADMIN_TELEGRAM_ID):
    with database.SessionLocal() as session:
        admins.grant(session, telegram_id, "test")
        session.commit()


def waiting_payout(database, telegram_id=PROVIDER_TELEGRAM_ID, amount=50):
    """Retrait en attente de l'admin : l'argent du wallet vient d'un montant
    reçu différent, qui ne se retire jamais sans vérification."""
    with database.SessionLocal() as session:
        account_id = ledger.account_id_for(session, ledger.TELEGRAM, telegram_id)
        if account_id is None or profils_de_test.profils.provider_profile(session, account_id) is None:
            profils_de_test.provider(session, telegram_id)
            account_id = ledger.account_id_for(session, ledger.TELEGRAM, telegram_id)
        ledger.record_mismatch_credit(
            session, account_id=account_id, currency="USD", amount=100, reference=f"REF-{nonce()}", mission_id=0
        )
        destination = profils_de_test.payout_destination(session, account_id)
        session.commit()
        payout = mobile_money.request_payout(
            session, account_id=account_id, amount=amount, currency="USD", destination_id=destination
        )
        assert payout.status == "awaiting_approval"
        return payout.id


@pytest.fixture
def admin(client, env, alerts):
    """Téléphone d'un admin, vérifié par Google ou Apple."""
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone, telegram_id=ADMIN_TELEGRAM_ID)
    grant_admin(database)
    attest(database, tokens)
    return tokens, phone


def test_only_an_admin_sees_the_withdrawals_waiting(client, env, alerts):
    database, _ = env
    phone = Phone()
    someone = login(client, database, phone, telegram_id=OTHER_TELEGRAM_ID)
    attest(database, someone)
    waiting_payout(database)

    response = signed_get(client, someone, phone, PAYOUTS)

    assert response.status_code == 403
    assert response.json()["detail"] == {"code": "not_admin"}


def test_an_unsigned_admin_request_is_refused(client, env, admin):
    tokens, _ = admin
    assert client.get(PAYOUTS, headers=bearer(tokens)).json()["detail"] == {"code": "invalid_timestamp"}


def test_an_admin_approves_a_withdrawal_from_the_app(client, env, admin):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)

    listing = signed_get(client, tokens, phone, PAYOUTS)
    assert listing.status_code == 200, listing.text
    [shown] = listing.json()["payouts"]
    assert (shown["id"], shown["own"], shown["phone"]) == (payout_id, False, "+243970000000")
    assert not any("telegram" in key for key in shown)

    approved = post(client, tokens, phone, f"{PAYOUTS}/{payout_id}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["payout"]["status"] == "succeeded"

    from backend.app.models import Payout

    with database.SessionLocal() as session:
        payout = session.get(Payout, payout_id)
        assert payout.decided_by_account_id == _account(database, ADMIN_TELEGRAM_ID)
        assert payout.decided_by_telegram_id is None


def test_an_admin_never_approves_their_own_withdrawal_in_the_app(client, env, admin):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database, telegram_id=ADMIN_TELEGRAM_ID)

    [shown] = signed_get(client, tokens, phone, PAYOUTS).json()["payouts"]
    refused = post(client, tokens, phone, f"{PAYOUTS}/{payout_id}/approve")

    assert shown["own"] is True
    assert refused.status_code == 403 and refused.json()["detail"] == {"code": "own_payout"}


def test_a_money_decision_needs_a_verified_phone_past_its_delay(client, env, alerts):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone, telegram_id=ADMIN_TELEGRAM_ID)
    grant_admin(database)
    payout_id = waiting_payout(database)

    # Lire est possible ; décider, non, tant que le téléphone n'est pas vérifié.
    assert signed_get(client, tokens, phone, PAYOUTS).status_code == 200
    unverified = post(client, tokens, phone, f"{PAYOUTS}/{payout_id}/approve")
    assert unverified.status_code == 403 and unverified.json()["detail"] == {"code": "device_not_attested"}

    from backend.app.models import Device

    attest(database, tokens)
    with database.SessionLocal() as session:
        session.get(Device, tokens["device_id"]).money_unlocked_at = datetime.utcnow() + timedelta(hours=1)
        session.commit()
    locked = post(client, tokens, phone, f"{PAYOUTS}/{payout_id}/approve")
    assert locked.status_code == 403 and locked.json()["detail"] == {"code": "new_device_locked"}


def test_a_rejected_withdrawal_returns_the_money_and_keeps_the_reason(client, env, admin):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)

    rejected = post(client, tokens, phone, f"{PAYOUTS}/{payout_id}/reject", b'{"reason": "numero douteux"}')

    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["payout"]["status"] == "rejected"
    assert rejected.json()["payout"]["failure_reason"] == "numero douteux"


def test_a_signed_decision_cannot_be_replayed(client, env, admin):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)
    path = f"{PAYOUTS}/{payout_id}/approve"
    value = nonce()

    first = signed_post(client, tokens, phone, path, nonce=value)
    again = signed_post(client, tokens, phone, path, nonce=value)

    assert first.status_code == 200 and again.status_code == 409


def test_cutting_a_flow_is_open_to_any_admin_phone_and_reopening_needs_a_verified_one(client, env, alerts):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone, telegram_id=ADMIN_TELEGRAM_ID)
    grant_admin(database)

    cut = post(client, tokens, phone, f"{SWITCHES}/payouts", b'{"open": false, "reason": "panne agregateur"}')
    assert cut.status_code == 200, cut.text
    assert cut.json()["changed"] is True
    assert {s["name"]: s["is_open"] for s in cut.json()["switches"]}["payouts"] is False

    refused = post(client, tokens, phone, f"{SWITCHES}/payouts", b'{"open": true, "reason": "verifie"}')
    assert refused.status_code == 403 and refused.json()["detail"] == {"code": "device_not_attested"}

    attest(database, tokens)
    reopened = post(client, tokens, phone, f"{SWITCHES}/payouts", b'{"open": true, "reason": "verifie"}')
    assert reopened.status_code == 200 and reopened.json()["changed"] is True

    from backend.app.models import MoneySwitchEvent

    with database.SessionLocal() as session:
        events = session.query(MoneySwitchEvent).order_by(MoneySwitchEvent.id).all()
        assert [(e.source, e.by_account_id, e.by_telegram_id) for e in events] == [
            ("app", _account(database, ADMIN_TELEGRAM_ID), None)
        ] * 2


@pytest.mark.parametrize(
    "path,body,status,code",
    [
        ("/admin/money-switches/wallets", b'{"open": false, "reason": "x"}', 404, "unknown_switch"),
        ("/admin/money-switches/payouts", b'{"open": false}', 422, "invalid_request"),
        ("/admin/missions/999/dispute/decide", b'{"decision": "everything"}', 422, "invalid_request"),
        ("/admin/missions/999/dispute/decide", b'{"decision": "split", "provider_percentage": 140}', 422, "invalid_request"),
        ("/admin/payment-intents/999/resolve-mismatch", b'{"decision": "pay_mission"}', 404, "intent_not_found"),
        ("/admin/payment-intents/999/resolve-mismatch", b'{"decision": "keep"}', 422, "invalid_request"),
    ],
)
def test_admin_decisions_refuse_unknown_targets_and_impossible_choices(client, env, admin, path, body, status, code):
    tokens, phone = admin

    response = post(client, tokens, phone, f"{API}{path}", body)

    assert response.status_code == status, response.text
    assert response.json()["detail"] == {"code": code}


def test_the_admin_lists_open_disputes_and_payment_mismatches(client, env, admin):
    tokens, phone = admin

    disputes = signed_get(client, tokens, phone, f"{API}/admin/disputes")
    mismatches = signed_get(client, tokens, phone, f"{API}/admin/payment-mismatches")
    switches = signed_get(client, tokens, phone, SWITCHES)

    assert disputes.status_code == 200 and disputes.json() == {"disputes": []}
    assert mismatches.status_code == 200 and mismatches.json() == {"intents": []}
    assert {s["name"] for s in switches.json()["switches"]} == {"collections", "payouts", "service"}
