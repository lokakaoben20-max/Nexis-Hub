"""Comptes entreprises dans l'API de l'app : création de l'espace et équipe
(`/api/app/v1/organizations/...`, backend/app/public.py).

Ce qui est vérifié de bout en bout : les écritures sont signées par la clé
du téléphone sur le chemin exact (l'entreprise y est : une demande signée
pour l'une ne vaut pas pour l'autre) ; la création et l'invitation exigent
une clé d'idempotence et ne se font qu'une fois ; une personne qui n'est pas
ou plus membre, ou sans le droit, ne voit ni ne change rien ; aucune réponse
ne porte d'identifiant Telegram.
"""

import json
from datetime import datetime

from sqlalchemy import func, select

from backend.app import app_sessions, idempotency
from backend.tests import profils_de_test
from backend.tests.test_app_public_api import API, bearer, client, env, login, walk_keys  # noqa: F401 - fixtures
from test_app_sessions import PHONE, Phone

ORGANIZATIONS = f"{API}/organizations"
SECOND = "+243810000002"
THIRD = "+243810000003"
FIELDS = {
    "legal_name": "Kasa Services SARLU",
    "legal_form": "sarlu",
    "activity": "provides",
    "rccm": "CD/KNG/RCCM/24-B-01234",
    "idnat": "01-H4900-N12345K",
    "nif": "A1234567B",
    "commune": "Gombe",
    "email": "contact@kasa.cd",
}


class Counter:
    value = 0


class Person:
    """Une personne connectée à l'app, avec son téléphone et sa session."""

    def __init__(self, client, database, telegram_id, number, *, verified=True):
        self.phone = Phone()
        self.tokens = login(client, database, self.phone, telegram_id=telegram_id, number=number)
        self.client = client
        with database.SessionLocal() as session:
            from backend.app import models

            self.account_id = session.scalar(
                select(models.NexisAccount.id).where(models.NexisAccount.phone_e164 == number)
            )
            profils_de_test.client(session, telegram_id)
            if verified:
                profils_de_test.identite_acceptee(session, self.account_id)
            session.commit()

    def headers(self, method, path, body=b"", *, key=None):
        Counter.value += 1
        timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
        nonce = f"nonce-org-{Counter.value:06d}-abcdefghijklmnop"
        message = app_sessions.request_message(
            method=method, path=path, body=body, timestamp=timestamp, nonce=nonce,
            access_token=self.tokens["access_token"],
        )
        headers = {
            **bearer(self.tokens),
            "Content-Type": "application/json",
            "X-Request-Timestamp": timestamp,
            "X-Request-Nonce": nonce,
            "X-Request-Signature": self.phone.sign(message),
        }
        if key is not None:
            headers[idempotency.HEADER] = key
        return headers

    def send(self, method, path, payload=None, *, key=None, signed_path=None):
        body = b"" if payload is None else json.dumps(payload).encode()
        headers = self.headers(method, signed_path or path, body, key=key)
        return self.client.request(method, path, content=body, headers=headers)

    def get(self, path):
        return self.client.get(path, headers=bearer(self.tokens))

    def create(self, key="creation-0001", **changes):
        return self.send("POST", ORGANIZATIONS, {**FIELDS, **changes}, key=key)

    def invite(self, org, number, role, key, rights=None):
        payload = {"phone": number, "role": role}
        if rights is not None:
            payload["rights"] = rights
        return self.send("POST", f"{ORGANIZATIONS}/{org}/members", payload, key=key)

    def accept(self, org, member_id):
        return self.send("POST", f"{ORGANIZATIONS}/{org}/invitations/{member_id}/accept")


def code(response):
    return response.json()["detail"]["code"]


def count(database, model):
    with database.SessionLocal() as session:
        return session.scalar(select(func.count()).select_from(model))


def setup_org(client, env):
    database, _ = env
    rep = Person(client, database, 601, PHONE)
    created = rep.create()
    assert created.status_code == 200, created.text
    return database, rep, created.json()["organization"]["id"]


# --- Création ------------------------------------------------------------------


def test_a_verified_person_creates_a_space_once_even_if_the_request_is_sent_twice(client, env):
    database, _ = env
    rep = Person(client, database, 601, PHONE)
    from backend.app import models

    first = rep.create(key="creation-0001")
    again = rep.create(key="creation-0001")

    assert first.status_code == 200, first.text
    assert again.json() == first.json()
    organization = first.json()["organization"]
    assert organization["status"] == "draft" and organization["my_role"] == "representative"
    assert organization["balances"] == {"USD": "0.00", "CDF": "0.00"}
    assert "withdraw" in organization["my_rights"]
    assert count(database, models.Organization) == 1
    assert not any("telegram" in key.lower() for key in walk_keys(first.json()))


def test_creation_needs_a_signature_and_an_idempotency_key(client, env):
    database, _ = env
    rep = Person(client, database, 601, PHONE)
    from backend.app import models

    body = json.dumps(FIELDS).encode()
    unsigned = client.post(ORGANIZATIONS, content=body, headers={**bearer(rep.tokens), idempotency.HEADER: "creation-0002"})
    no_key = rep.send("POST", ORGANIZATIONS, FIELDS)

    assert unsigned.status_code == 400 and code(unsigned) == "invalid_timestamp"
    assert no_key.status_code == 400 and code(no_key) == "idempotency_key_required"
    assert count(database, models.Organization) == 0


def test_a_person_never_verified_is_told_to_verify_first(client, env):
    database, _ = env
    person = Person(client, database, 601, PHONE, verified=False)

    response = person.create()

    assert response.status_code == 403 and code(response) == "creator_not_verified"


def test_a_taken_name_or_a_reserved_name_is_refused_with_a_clear_code(client, env):
    database, rep, _ = setup_org(client, env)
    other = Person(client, database, 602, SECOND)

    taken = other.create(key="creation-0003", legal_name="KASA services", rccm="R2", idnat="I2", nif="N2")
    reserved = other.create(key="creation-0004", legal_name="Nexis-Hub Pro", rccm="R3", idnat="I3", nif="N3")
    rccm = other.create(key="creation-0005", legal_name="Autre", rccm="cd kng rccm 24 b 01234", idnat="I4", nif="N4")

    assert (taken.status_code, code(taken)) == (409, "name_taken")
    assert (reserved.status_code, code(reserved)) == (422, "name_reserved")
    assert (rccm.status_code, code(rccm)) == (409, "rccm_taken")


# --- Équipe ----------------------------------------------------------------------


def test_an_invited_person_sees_the_invitation_accepts_it_and_joins_the_team(client, env):
    database, rep, org = setup_org(client, env)
    ana = Person(client, database, 602, SECOND)

    invited = rep.invite(org, SECOND, "accountant", "invite-0001")
    assert invited.status_code == 200, invited.text
    mine = ana.get(f"{API}/me/organizations").json()
    assert mine["organizations"] == []
    [invitation] = mine["invitations"]
    assert invitation["organization"]["legal_name"] == FIELDS["legal_name"]
    assert invitation["role"] == "accountant" and invitation["identity_required"] is False

    accepted = ana.accept(org, invitation["member_id"])
    assert accepted.status_code == 200, accepted.text
    [space] = ana.get(f"{API}/me/organizations").json()["organizations"]
    assert space["my_role"] == "accountant" and "balances" in space
    team = ana.get(f"{ORGANIZATIONS}/{org}/members").json()["members"]
    assert {(member["role"], member["status"]) for member in team} == {("representative", "active"), ("accountant", "active")}
    assert all(member["phone"].startswith("+243•••••") for member in team)
    assert not any("telegram" in key.lower() for key in walk_keys(team))


def test_the_same_invitation_sent_twice_creates_one_line(client, env):
    database, rep, org = setup_org(client, env)
    Person(client, database, 602, SECOND)
    from backend.app import models

    first = rep.invite(org, SECOND, "manager", "invite-0002")
    again = rep.invite(org, SECOND, "manager", "invite-0002")
    other_key = rep.invite(org, SECOND, "manager", "invite-0003")

    assert again.json() == first.json()
    assert other_key.status_code == 409 and code(other_key) == "already_invited"
    assert count(database, models.OrganizationMember) == 2


def test_a_worker_without_the_team_right_sees_neither_the_team_nor_the_balance(client, env):
    database, rep, org = setup_org(client, env)
    worker = Person(client, database, 602, SECOND)
    member_id = rep.invite(org, SECOND, "worker", "invite-0004").json()["member"]["id"]
    assert worker.accept(org, member_id).status_code == 200

    space = worker.get(f"{ORGANIZATIONS}/{org}").json()["organization"]
    team = worker.get(f"{ORGANIZATIONS}/{org}/members")

    assert "balances" not in space and space["my_rights"] == []
    assert team.status_code == 403 and code(team) == "organization_forbidden"


def test_an_unverified_worker_is_asked_to_verify_and_the_invitation_waits(client, env):
    database, rep, org = setup_org(client, env)
    ben = Person(client, database, 602, SECOND, verified=False)
    member_id = rep.invite(org, SECOND, "worker", "invite-0005").json()["member"]["id"]

    assert ben.get(f"{API}/me/organizations").json()["invitations"][0]["identity_required"] is True
    response = ben.accept(org, member_id)

    assert response.status_code == 403 and code(response) == "identity_not_verified"
    assert ben.get(f"{API}/me/organizations").json()["invitations"][0]["member_id"] == member_id


def test_an_outsider_sees_nothing_and_changes_nothing(client, env):
    database, rep, org = setup_org(client, env)
    outsider = Person(client, database, 602, SECOND)
    Person(client, database, 603, THIRD)

    read = outsider.get(f"{ORGANIZATIONS}/{org}")
    missing = outsider.get(f"{ORGANIZATIONS}/999999")
    invite = outsider.invite(org, THIRD, "manager", "invite-0006")

    assert (read.status_code, code(read)) == (403, "organization_forbidden")
    assert (missing.status_code, code(missing)) == (403, "organization_forbidden")
    assert (invite.status_code, code(invite)) == (403, "organization_forbidden")


def test_a_request_signed_for_one_organization_does_not_work_for_another(client, env):
    database, rep, org = setup_org(client, env)
    second = rep.create(key="creation-0006", legal_name="Deuxième", rccm="R2", idnat="I2", nif="N2").json()
    Person(client, database, 602, SECOND)
    payload = {"phone": SECOND, "role": "manager"}

    response = rep.send(
        "POST", f"{ORGANIZATIONS}/{second['organization']['id']}/members", payload,
        key="invite-0007", signed_path=f"{ORGANIZATIONS}/{org}/members",
    )

    assert response.status_code == 401


def test_a_removed_member_loses_access_and_the_representative_stays(client, env):
    database, rep, org = setup_org(client, env)
    ana = Person(client, database, 602, SECOND)
    member_id = rep.invite(org, SECOND, "manager", "invite-0008").json()["member"]["id"]
    ana.accept(org, member_id)
    rep_member = rep.get(f"{ORGANIZATIONS}/{org}").json()["organization"]["my_member_id"]

    removed = rep.send("DELETE", f"{ORGANIZATIONS}/{org}/members/{member_id}")
    representative = rep.send("DELETE", f"{ORGANIZATIONS}/{org}/members/{rep_member}")

    assert removed.status_code == 200 and removed.json()["member"]["status"] == "revoked"
    assert ana.get(f"{ORGANIZATIONS}/{org}").status_code == 403
    assert ana.get(f"{API}/me/organizations").json() == {"organizations": [], "invitations": []}
    assert (representative.status_code, code(representative)) == (409, "representative_not_removable")


def test_the_representative_adapts_rights_and_a_member_leaves(client, env):
    database, rep, org = setup_org(client, env)
    ana = Person(client, database, 602, SECOND)
    member_id = rep.invite(org, SECOND, "manager", "invite-0009").json()["member"]["id"]
    ana.accept(org, member_id)

    changed = rep.send("PUT", f"{ORGANIZATIONS}/{org}/members/{member_id}", {"role": "manager", "rights": ["see_team"]})
    forbidden = rep.send(
        "PUT", f"{ORGANIZATIONS}/{org}/members/{member_id}", {"role": "manager", "rights": ["withdraw"]}
    )
    by_member = ana.send("PUT", f"{ORGANIZATIONS}/{org}/members/{member_id}", {"role": "manager"})

    assert changed.status_code == 200, changed.text
    assert changed.json()["member"]["rights"] == ["see_team"] and changed.json()["member"]["custom_rights"]
    assert "balances" not in ana.get(f"{ORGANIZATIONS}/{org}").json()["organization"]
    assert (forbidden.status_code, code(forbidden)) == (422, "right_not_editable")
    assert (by_member.status_code, code(by_member)) == (403, "organization_forbidden")

    left = ana.send("POST", f"{ORGANIZATIONS}/{org}/leave")
    assert left.status_code == 200 and left.json()["member"]["status"] == "revoked"
    assert ana.get(f"{ORGANIZATIONS}/{org}").status_code == 403


def test_a_space_can_name_another_person_as_representative(client, env):
    database, _ = env
    assistant = Person(client, database, 601, PHONE)
    boss = Person(client, database, 602, SECOND)

    created = assistant.create(representative_phone=SECOND)
    assert created.status_code == 200, created.text
    org = created.json()["organization"]["id"]
    assert created.json()["organization"]["my_role"] == "manager"

    [invitation] = boss.get(f"{API}/me/organizations").json()["invitations"]
    assert invitation["role"] == "representative"
    assert boss.accept(org, invitation["member_id"]).status_code == 200
    assert boss.get(f"{ORGANIZATIONS}/{org}").json()["organization"]["my_role"] == "representative"


def test_declining_an_invitation(client, env):
    database, rep, org = setup_org(client, env)
    ana = Person(client, database, 602, SECOND)
    member_id = rep.invite(org, SECOND, "manager", "invite-0010").json()["member"]["id"]

    declined = ana.send("POST", f"{ORGANIZATIONS}/{org}/invitations/{member_id}/decline")
    again = ana.accept(org, member_id)

    assert declined.json()["member"]["status"] == "declined"
    assert (again.status_code, code(again)) == (409, "invitation_not_pending")
