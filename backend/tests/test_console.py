"""Console d'équipe (backend/app/console.py, console_web.py) : connexion par
le téléphone de l'admin, et décisions d'argent préparées sur l'ordinateur,
confirmées sur le téléphone. Décision de Ben du 12/12/2026."""

import json
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app import app_sessions, console, models
from backend.app.app_auth import AuthError
from backend.tests.test_app_admin_api import (  # noqa: F401 (fixtures)
    ADMIN_TELEGRAM_ID,
    OTHER_TELEGRAM_ID,
    admin,
    grant_admin,
    nonce,
    post,
    signed_get,
    waiting_payout,
)
from backend.tests.test_app_public_api import API, Phone, alerts, attest, client, env, login  # noqa: F401 (fixtures)

CONSOLE = "/api/console/v1"
WRITE = {"X-Nexis-Console": "1"}
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


@pytest.fixture
def browser(env):
    """L'ordinateur de l'équipe : HTTPS, comme en ligne (cookie `__Host-`)."""
    _, public = env
    return TestClient(public.app, base_url="https://testserver", headers={"User-Agent": CHROME})


def phone_post(client, tokens, phone, path, payload):
    return post(client, tokens, phone, path, json.dumps(payload).encode())


def scan(qr_payload):
    """Ce que lit l'app dans le code : `nexishub://console?l=...&c=...`."""
    query = qr_payload.split("?", 1)[1]
    values = dict(part.split("=", 1) for part in query.split("&"))
    return values["l"], values["c"]


def start(browser, env):
    """Ouvre une connexion ; rend la réponse et ce que le téléphone lirait."""
    database, _ = env
    started = browser.post(f"{CONSOLE}/logins", headers=WRITE)
    assert started.status_code == 200, started.text
    body = started.json()
    assert body["qr_svg"].startswith("<svg")
    with database.SessionLocal() as session:
        login = session.query(models.ConsoleLogin).filter_by(public_id=body["login_id"]).one()
    return body, login


@pytest.fixture
def qr(monkeypatch):
    """Garde le contenu du code dessiné : en vrai, le téléphone le lit à l'écran."""
    seen = []
    original = console.start_login

    def remember(*args, **kwargs):
        started = original(*args, **kwargs)
        seen.append(started.qr_payload)
        return started

    monkeypatch.setattr(console, "start_login", remember)
    return seen


def connect(client, browser, env, admin, qr):
    tokens, phone = admin
    body, _ = start(browser, env)
    login_id, code = scan(qr[-1])
    approved = phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", {"login_id": login_id, "code": code})
    assert approved.status_code == 200, approved.text
    finished = browser.post(f"{CONSOLE}/logins/{login_id}/finish", json={"browser_secret": body["browser_secret"]}, headers=WRITE)
    assert finished.json() == {"status": "approved"}
    return login_id


# --- Connexion ---------------------------------------------------------------------


def test_an_admin_connects_a_computer_by_scanning_the_code(client, browser, env, admin, qr):
    tokens, phone = admin
    body, _ = start(browser, env)
    login_id, code = scan(qr[-1])
    finish = lambda: browser.post(f"{CONSOLE}/logins/{login_id}/finish", json={"browser_secret": body["browser_secret"]}, headers=WRITE)  # noqa: E731

    assert finish().json() == {"status": "waiting"}
    looked = phone_post(client, tokens, phone, f"{API}/admin/console-logins/look", {"login_id": login_id, "code": code})
    assert looked.status_code == 200, looked.text
    assert looked.json()["login"]["browser"] == "Chrome · Windows"
    assert finish().json() == {"status": "scanned"}
    assert browser.get(f"{CONSOLE}/me").status_code == 401

    phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", {"login_id": login_id, "code": code})
    approved = finish()

    assert approved.json() == {"status": "approved"}
    cookie = approved.headers["set-cookie"]
    assert cookie.startswith("__Host-nexis_console=")
    for flag in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"):
        assert flag.lower() in cookie.lower()
    me = browser.get(f"{CONSOLE}/me")
    assert me.status_code == 200, me.text
    assert me.json()["phone_label"] == "Samsung A54"
    # Une seule session par connexion.
    assert finish().json() == {"status": "expired"}


def test_only_this_browser_can_collect_the_session(client, browser, env, admin, qr):
    tokens, phone = admin
    body, _ = start(browser, env)
    login_id, code = scan(qr[-1])
    phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", {"login_id": login_id, "code": code})

    stolen = browser.post(f"{CONSOLE}/logins/{login_id}/finish", json={"browser_secret": code}, headers=WRITE)

    assert stolen.status_code == 404


def test_a_wrong_code_or_an_old_login_is_refused_on_the_phone(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    start(browser, env)
    login_id, code = scan(qr[-1])

    wrong = phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", {"login_id": login_id, "code": "autre"})
    assert wrong.status_code == 404
    with database.SessionLocal() as session:
        row = session.query(models.ConsoleLogin).filter_by(public_id=login_id).one()
        row.created_at, row.expires_at = row.created_at - timedelta(minutes=5), row.expires_at - timedelta(minutes=5)
        session.commit()
    old = phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", {"login_id": login_id, "code": code})
    assert old.status_code == 410 and old.json()["detail"] == {"code": "console_login_expired"}


def test_only_a_verified_admin_phone_connects_a_computer(client, browser, env, alerts, qr):
    database, _ = env
    phone = Phone()
    tokens = login(client, database, phone, telegram_id=OTHER_TELEGRAM_ID)
    start(browser, env)
    login_id, code = scan(qr[-1])
    payload = {"login_id": login_id, "code": code}

    not_admin = phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", payload)
    assert not_admin.status_code == 403 and not_admin.json()["detail"] == {"code": "not_admin"}
    grant_admin(database, OTHER_TELEGRAM_ID)
    unverified = phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", payload)
    assert unverified.status_code == 403 and unverified.json()["detail"] == {"code": "device_not_attested"}
    attest(database, tokens)
    assert phone_post(client, tokens, phone, f"{API}/admin/console-logins/approve", payload).status_code == 200


def test_a_login_refused_on_the_phone_never_opens(client, browser, env, admin, qr):
    tokens, phone = admin
    body, _ = start(browser, env)
    login_id, code = scan(qr[-1])

    phone_post(client, tokens, phone, f"{API}/admin/console-logins/refuse", {"login_id": login_id, "code": code})
    finished = browser.post(f"{CONSOLE}/logins/{login_id}/finish", json={"browser_secret": body["browser_secret"]}, headers=WRITE)

    assert finished.json() == {"status": "refused"}
    assert "set-cookie" not in finished.headers


def test_writes_need_the_console_header_and_our_origin(browser):
    assert browser.post(f"{CONSOLE}/logins").json()["detail"] == {"code": "console_header_missing"}
    foreign = browser.post(f"{CONSOLE}/logins", headers={**WRITE, "Origin": "https://evil.example"})
    assert foreign.json()["detail"] == {"code": "foreign_origin"}
    assert browser.post(f"{CONSOLE}/logins", headers={**WRITE, "Origin": "https://testserver"}).status_code == 200


def test_one_address_cannot_flood_logins(browser):
    for _ in range(console.MAX_LOGINS_PER_ADDRESS):
        assert browser.post(f"{CONSOLE}/logins", headers=WRITE).status_code == 200
    assert browser.post(f"{CONSOLE}/logins", headers=WRITE).status_code == 429


def test_the_console_page_forbids_outside_scripts_and_frames(browser):
    page = browser.get("/console")
    assert page.status_code == 200
    policy = page.headers["content-security-policy"]
    assert "script-src 'self'" in policy and "frame-ancestors 'none'" in policy
    assert page.headers["x-frame-options"] == "DENY"
    assert browser.get("/console/assets/console.js").status_code == 200
    assert browser.get("/console/assets/..%2Fconsole.py").status_code == 404
    assert browser.get("/console/assets/OFL-Inter.txt").status_code == 404
    font = browser.get("/console/assets/Inter.ttf")
    assert font.status_code == 200 and font.headers["content-type"] == "font/ttf"
    assert "max-age" in font.headers["cache-control"]
    assert page.headers["cache-control"] == "no-store"
    # La page ne charge rien d'ailleurs et n'écrit aucune donnée comme HTML.
    html = page.text
    assert "http://" not in html and "https://" not in html
    script = browser.get("/console/assets/console.js").text
    assert "innerHTML" not in script and "insertAdjacentHTML" not in script and "eval(" not in script


# --- Session ---------------------------------------------------------------------


def _session(database):
    with database.SessionLocal() as session:
        return session.query(models.ConsoleSession).one()


def test_a_session_ends_after_an_idle_hour(client, browser, env, admin, qr):
    database, _ = env
    connect(client, browser, env, admin, qr)
    with database.SessionLocal() as session:
        row = session.query(models.ConsoleSession).one()
        row.last_seen_at = datetime.utcnow() - timedelta(minutes=61)
        session.commit()

    assert browser.get(f"{CONSOLE}/me").status_code == 401
    assert _session(database).revoked_reason == "idle"


def test_a_session_ends_after_eight_hours_even_when_used(client, browser, env, admin, qr):
    database, _ = env
    connect(client, browser, env, admin, qr)
    with database.SessionLocal() as session:
        row = session.query(models.ConsoleSession).one()
        row.created_at -= timedelta(hours=8)
        row.expires_at -= timedelta(hours=8)
        session.commit()

    assert browser.get(f"{CONSOLE}/me").status_code == 401
    assert _session(database).revoked_reason == "expired"


def test_cutting_the_phone_or_the_admin_role_closes_the_console(client, browser, env, admin, qr):
    database, _ = env
    tokens, _ = admin
    connect(client, browser, env, admin, qr)
    with database.SessionLocal() as session:
        device = session.get(models.Device, tokens["device_id"])
        device.revoked_at, device.revoked_reason = datetime.utcnow(), "lost_phone"
        session.commit()

    assert browser.get(f"{CONSOLE}/me").status_code == 401
    assert _session(database).revoked_reason == "phone_revoked"


def test_the_phone_lists_and_closes_its_computers(client, browser, env, admin, qr):
    tokens, phone = admin
    connect(client, browser, env, admin, qr)

    [listed] = signed_get(client, tokens, phone, f"{API}/admin/console-sessions").json()["sessions"]
    assert listed["browser"] == "Chrome · Windows" and listed["confirms_here"] is True
    from backend.tests.test_app_admin_api import nonce as next_nonce
    from backend.tests.test_app_public_api import bearer

    path = f"{API}/admin/console-sessions/{listed['id']}"
    timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
    value = next_nonce()
    message = app_sessions.request_message(
        method="DELETE", path=path, body=b"", timestamp=timestamp, nonce=value, access_token=tokens["access_token"]
    )
    headers = {**bearer(tokens), "X-Request-Timestamp": timestamp, "X-Request-Nonce": value, "X-Request-Signature": phone.sign(message)}
    assert client.delete(path, headers=headers).status_code == 200
    assert browser.get(f"{CONSOLE}/me").status_code == 401


# --- Décisions d'argent ---------------------------------------------------------------------


def ask(browser, action, target, params=None):
    response = browser.post(
        f"{CONSOLE}/confirmations", json={"action": action, "target": str(target), "params": params or {}}, headers=WRITE
    )
    assert response.status_code == 200, response.text
    return response.json()["confirmation"]


def pending(client, tokens, phone):
    response = signed_get(client, tokens, phone, f"{API}/admin/confirmations")
    assert response.status_code == 200, response.text
    return response.json()["confirmations"]


def test_a_withdrawal_validated_on_the_computer_leaves_only_after_the_phone(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)
    connect(client, browser, env, admin, qr)
    [shown] = browser.get(f"{CONSOLE}/payouts").json()["payouts"]
    assert shown["id"] == payout_id

    asked = ask(browser, "payout_approve", payout_id)
    assert asked["status"] == "pending" and 10 <= asked["number"] <= 99
    with database.SessionLocal() as session:
        assert session.get(models.Payout, payout_id).status == "awaiting_approval"
        # Le téléphone est prévenu, sans montant ni nombre.
        [notice] = session.query(models.Notification).filter(
            models.Notification.message_key == "console_confirmation_waiting"
        ).all()
        assert notice.recipient_account_id == session.get(models.Device, tokens["device_id"]).account_id
        assert notice.params == {} and str(asked["number"]) not in str(notice.params)

    [waiting] = pending(client, tokens, phone)
    assert "number" not in waiting and asked["number"] in waiting["choices"] and len(waiting["choices"]) == 3
    assert waiting["details"]["payout"]["phone"] == "+243970000000"
    confirmed = phone_post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/confirm", {"number": asked["number"]})

    assert confirmed.json() == {"status": "done", "result_code": None}
    assert browser.get(f"{CONSOLE}/confirmations/{asked['id']}").json()["confirmation"]["status"] == "done"
    with database.SessionLocal() as session:
        payout = session.get(models.Payout, payout_id)
        assert payout.status == "succeeded"
        assert payout.decided_by_account_id == session.get(models.Device, tokens["device_id"]).account_id
    # Une décision ne s'exécute qu'une fois.
    again = phone_post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/confirm", {"number": asked["number"]})
    assert again.status_code == 409


def test_a_wrong_number_refuses_and_disconnects_the_computer(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)
    connect(client, browser, env, admin, qr)
    asked = ask(browser, "payout_approve", payout_id)
    [waiting] = pending(client, tokens, phone)
    wrong = next(choice for choice in waiting["choices"] if choice != asked["number"])

    refused = phone_post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/confirm", {"number": wrong})

    assert refused.status_code == 403 and refused.json()["detail"] == {"code": "wrong_number"}
    assert browser.get(f"{CONSOLE}/me").status_code == 401
    with database.SessionLocal() as session:
        assert session.get(models.Payout, payout_id).status == "awaiting_approval"


def test_not_me_on_the_phone_disconnects_the_computer(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)
    connect(client, browser, env, admin, qr)
    ask(browser, "payout_approve", payout_id)
    [waiting] = pending(client, tokens, phone)

    assert post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/refuse").status_code == 200

    assert browser.get(f"{CONSOLE}/me").status_code == 401
    assert _session(database).revoked_reason == "refused_on_phone"


def test_another_phone_of_the_same_admin_cannot_confirm(client, browser, env, admin, qr):
    database, _ = env
    payout_id = waiting_payout(database)
    connect(client, browser, env, admin, qr)
    ask(browser, "payout_approve", payout_id)
    other = Phone()
    other_tokens = login(client, database, other, telegram_id=ADMIN_TELEGRAM_ID)
    attest(database, other_tokens)

    assert pending(client, other_tokens, other) == []


def test_the_rules_of_the_decision_still_apply(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    own = waiting_payout(database, telegram_id=ADMIN_TELEGRAM_ID)
    connect(client, browser, env, admin, qr)
    asked = ask(browser, "payout_approve", own)
    [waiting] = pending(client, tokens, phone)

    confirmed = phone_post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/confirm", {"number": asked["number"]})

    assert confirmed.json() == {"status": "failed", "result_code": "own_payout"}


def test_a_confirmation_expires_after_two_minutes(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    payout_id = waiting_payout(database)
    connect(client, browser, env, admin, qr)
    asked = ask(browser, "payout_approve", payout_id)
    with database.SessionLocal() as session:
        row = session.query(models.ConsoleConfirmation).one()
        row.created_at, row.expires_at = row.created_at - timedelta(minutes=3), row.expires_at - timedelta(minutes=3)
        session.commit()

    assert pending(client, tokens, phone) == []
    assert browser.get(f"{CONSOLE}/confirmations/{asked['id']}").json()["confirmation"]["status"] == "expired"


def test_cutting_a_flow_needs_no_phone_but_reopening_does(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    connect(client, browser, env, admin, qr)

    cut = browser.post(f"{CONSOLE}/switches/payouts/cut", json={"reason": "contrôle"}, headers=WRITE)
    assert cut.status_code == 200 and cut.json()["changed"] is True
    asked = ask(browser, "switch_open", "payouts", {"reason": "numéros vérifiés"})
    [waiting] = pending(client, tokens, phone)
    assert waiting["details"] == {"switch": "payouts", "reason": "numéros vérifiés"}
    phone_post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/confirm", {"number": asked["number"]})

    switches = {item["name"]: item for item in browser.get(f"{CONSOLE}/switches").json()["switches"]}
    assert switches["payouts"]["is_open"] is True


def test_the_dollar_rate_changes_only_after_the_phone(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    connect(client, browser, env, admin, qr)
    assert browser.get(f"{CONSOLE}/rate").json()["rate"] == {"current": None, "min": "500", "max": "20000"}
    assert browser.get(f"{CONSOLE}/held-diagnostics").json() == {"diagnostics": []}
    assert browser.get(f"{CONSOLE}/summary").json()["waiting"]["held_diagnostics"] == 0

    asked = ask(browser, "rate_set", "CDF", {"rate": "2850.00", "reason": "taux du marché du jour"})
    [waiting] = pending(client, tokens, phone)
    assert waiting["details"] == {
        "rate": {"currency": "CDF", "new_rate": "2850.00", "current_rate": None, "reason": "taux du marché du jour"}
    }
    assert browser.get(f"{CONSOLE}/rate").json()["rate"]["current"] is None  # rien avant le téléphone
    phone_post(client, tokens, phone, f"{API}/admin/confirmations/{waiting['id']}/confirm", {"number": asked["number"]})
    current = browser.get(f"{CONSOLE}/rate").json()["rate"]["current"]
    assert (current["rate"], current["reason"]) == ("2850.00", "taux du marché du jour")
    with database.SessionLocal() as session:
        row = session.query(models.ExchangeRate).one()
        assert row.set_by_account_id is not None


def test_impossible_decisions_are_refused_before_reaching_the_phone(client, browser, env, admin, qr):
    tokens, phone = admin
    connect(client, browser, env, admin, qr)

    for action, target, params, code in [
        ("payout_approve", "999999", {}, "payout_not_found"),
        ("dispute_decide", "1", {"decision": "tout_garder"}, "invalid_request"),
        ("switch_open", "payouts", {}, "invalid_request"),
        ("rate_set", "CDF", {"rate": "28500", "reason": "faute de frappe"}, "rate_out_of_bounds"),
        ("rate_set", "USD", {"rate": "2850", "reason": "autre devise"}, "invalid_request"),
        ("diagnostic_held_decide", "1", {"decision": "refund"}, "diagnostic_not_held"),
        ("diagnostic_held_decide", "1", {"decision": "garder"}, "invalid_request"),
        ("virement", "1", {}, "unknown_action"),
    ]:
        response = browser.post(f"{CONSOLE}/confirmations", json={"action": action, "target": target, "params": params}, headers=WRITE)
        assert response.json()["detail"] == {"code": code}, action
    assert pending(client, tokens, phone) == []


def test_a_session_cannot_be_read_without_its_cookie(env):
    database, _ = env
    with database.SessionLocal() as session, pytest.raises(AuthError):
        console.authenticate(session, "jeton-inconnu")


# --- Équipe, sans argent : prestataires, services, demandes ----------------------

JPEG = b"\xff\xd8\xff\xe0" + b"piece" * 40


def pending_provider(database, telegram_id=7771, portfolio=None):
    from backend.app import ledger, profils
    from backend.tests import profils_de_test

    with database.SessionLocal() as session:
        profils_de_test.ensure_catalogue(session)
        account_id = ledger.account_id_for(session, ledger.TELEGRAM, telegram_id, create=True)
        profils.register_provider(
            session, account_id, full_name="Joël Mukendi", phone_number="+243997654321",
            services=["service_plomberie"], communes=["Lemba"], portfolio_file_ids=portfolio or ["telegram-photo"],
        )
        session.commit()
        return account_id


def test_a_provider_is_activated_only_once_his_identity_is_accepted(client, browser, env, admin, qr):
    from backend.tests import profils_de_test

    database, _ = env
    account_id = pending_provider(database)
    connect(client, browser, env, admin, qr)

    [shown] = browser.get(f"{CONSOLE}/providers").json()["providers"]
    assert shown["account_id"] == account_id and shown["full_name"] == "Joël Mukendi"
    assert "telegram_id" not in json.dumps(shown)
    # Photo reçue par Telegram : elle reste dans le bot. Aucune pièce ici.
    assert shown["files"] == {"portfolio": [{"telegram": True}]}
    assert shown["identity"] == {
        "verified": False, "status": None, "submission_id": None, "reference": None, "decided_at": None, "decided_by": None,
    }
    assert browser.get(f"{CONSOLE}/team-summary").json()["waiting"]["providers"] == 1

    path = f"{CONSOLE}/providers/{account_id}/decision"
    checks = {"profile_reviewed": True}
    unchecked = browser.post(path, json={"action": "verify", "checks": {}}, headers=WRITE)
    assert unchecked.status_code == 422 and unchecked.json()["detail"]["code"] == "checks_required"
    assert browser.post(path, json={"action": "verify"}, headers={}).status_code == 403
    without_identity = browser.post(path, json={"action": "verify", "checks": checks}, headers=WRITE)
    assert without_identity.status_code == 409 and without_identity.json()["detail"]["code"] == "identity_not_verified"

    with database.SessionLocal() as session:
        submission_id = profils_de_test.identite_acceptee(session, account_id).id
        session.commit()
    [shown] = browser.get(f"{CONSOLE}/providers").json()["providers"]
    assert shown["identity"]["verified"] is True and shown["identity"]["reference"] == f"ID-{submission_id:05d}"
    done = browser.post(path, json={"action": "verify", "checks": checks}, headers=WRITE)
    assert done.status_code == 200, done.text
    assert done.json()["provider"]["verified"] is True
    with database.SessionLocal() as session:
        # Le prestataire est prévenu, comme depuis le bot.
        assert session.query(models.Notification).filter_by(
            recipient_account_id=account_id, message_key="provider_verified_and_active"
        ).count() == 1
    suspended = browser.post(path, json={"action": "suspend"}, headers=WRITE)
    assert suspended.json()["provider"]["suspended"] is True


def test_team_reviews_answer_once(client, browser, env, admin, qr):
    from backend.app import crud, ledger, profils
    from backend.tests import profils_de_test

    database, _ = env
    with database.SessionLocal() as session:
        profils_de_test.ensure_catalogue(session)
        client_id = profils_de_test.client(session, 7781, first_name="Ana")
        need = crud.create_client_request(session, client_id, "Je cherche un vitrier à Gombe.")
        provider = profils_de_test.provider(session, 7782, full_name="Paul")
        proposal = crud.create_service_request(session, provider.account_id, "Vitrerie", "Je pose des vitres.")
        addition = profils.request_service_addition(session, provider.account_id, "service_electricite", "Six ans de métier.")
        session.commit()
        need_id, proposal_id, addition_id = need.id, proposal.id, addition.id
    connect(client, browser, env, admin, qr)

    waiting = browser.get(f"{CONSOLE}/team-summary").json()["waiting"]
    assert waiting == {
        "providers": 0, "service_additions": 1, "client_requests": 1, "service_requests": 1, "identities": 0, "profile_photos": 0,
        "organizations": 0,
    }
    [listed] = browser.get(f"{CONSOLE}/client-requests").json()["client_requests"]
    assert listed["client_name"] == "Ana" and listed["reference"] == f"BES-{need_id:04d}"

    answered = browser.post(f"{CONSOLE}/client-requests/{need_id}/decision", json={"accept": False, "note": "Pas encore."}, headers=WRITE)
    assert answered.json()["client_request"]["status"] == "rejected"
    again = browser.post(f"{CONSOLE}/client-requests/{need_id}/decision", json={"accept": True}, headers=WRITE)
    assert again.status_code == 409

    accepted = browser.post(f"{CONSOLE}/service-requests/{proposal_id}/decision", json={"accept": True}, headers=WRITE)
    assert accepted.json()["service_request"]["status"] == "accepted"
    approved = browser.post(f"{CONSOLE}/service-additions/{addition_id}/decision", json={"accept": True}, headers=WRITE)
    assert approved.json()["service_addition"]["status"] == "approved"
    with database.SessionLocal() as session:
        admin_account = session.get(models.Device, admin[0]["device_id"]).account_id
        assert session.get(models.ProviderServiceAddition, addition_id).decided_by_account_id == admin_account
        assert "service_electricite" in profils.provider_services(session, ledger.account_id_for(session, ledger.TELEGRAM, 7782))
    assert browser.get(f"{CONSOLE}/team-summary").json()["waiting"]["client_requests"] == 0


def test_missions_and_clients_are_listed_without_channel_ids(client, browser, env, admin, qr):
    from backend.tests import profils_de_test

    database, _ = env
    with database.SessionLocal() as session:
        profils_de_test.client(session, 7791, first_name="Ana")
    connect(client, browser, env, admin, qr)
    clients = browser.get(f"{CONSOLE}/clients").json()["clients"]
    assert any(item["name"] == "Ana" for item in clients)
    assert "telegram" not in json.dumps(clients)
    assert browser.get(f"{CONSOLE}/missions").status_code == 200
    assert browser.get(f"{CONSOLE}/missions?status=nimporte").status_code == 400
    assert browser.get(f"{CONSOLE}/missions?status=disputed").status_code == 200


def test_a_stored_document_is_read_only_by_the_console(client, browser, env, admin, qr, tmp_path, monkeypatch):
    from backend.app import fichiers, ledger

    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.delenv("FILES_ENCRYPTION_KEY", raising=False)
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())
    database, _ = env
    with database.SessionLocal() as session:
        owner = ledger.account_id_for(session, ledger.TELEGRAM, 7801, create=True)
        stored = fichiers.store_photo(session, owner, JPEG)
        session.commit()
        file_id = stored.id
    pending_provider(database, telegram_id=7802, portfolio=[file_id])

    assert browser.get(f"{CONSOLE}/files/{file_id}").status_code == 401
    connect(client, browser, env, admin, qr)
    [shown] = browser.get(f"{CONSOLE}/providers").json()["providers"]
    assert shown["files"]["portfolio"] == [{"id": file_id}]
    read = browser.get(f"{CONSOLE}/files/{file_id}")
    assert read.status_code == 200 and read.content == JPEG
    assert read.headers["content-type"] == "image/jpeg"
    assert "sandbox" in read.headers["content-security-policy"] and read.headers["cache-control"] == "no-store"
    assert browser.get(f"{CONSOLE}/files/{'0' * 32}").status_code == 404
