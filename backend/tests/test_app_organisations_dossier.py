"""Dossier d'une entreprise de bout en bout : l'app envoie les photos des
documents et le dossier (`/api/app/v1/organizations/{id}/...`), l'équipe
l'ouvre et décide dans la console (`/api/console/v1/organization-submissions`).

Ce qui est vérifié : les écritures sont signées sur le chemin exact ; l'envoi
du dossier exige une clé d'idempotence et ne se fait qu'une fois ; seul le
représentant agit ; chaque ouverture d'un document dans la console est
inscrite ; un document d'entreprise ne s'ouvre jamais par les routes
générales des fichiers ; la décision arrive dans l'app avec sa raison.
"""

import pytest
from sqlalchemy import func, select

from backend.app import conditions, fichiers, models, organisations
from backend.tests.identite_fichiers_de_test import GPS_MARK, jpeg
from backend.tests.test_app_admin_api import admin  # noqa: F401 - fixture
from backend.tests.test_app_organisations import FIELDS, ORGANIZATIONS, Person, code
from backend.tests.test_app_public_api import API, alerts, bearer, client, env, walk_keys  # noqa: F401 - fixtures
from backend.tests.test_console import CONSOLE, WRITE, browser, connect, qr  # noqa: F401 - fixtures

REP = "+243810000011"
MANAGER = "+243810000012"
CHECKS = {name: True for name in organisations.APPROVAL_CHECKS}


@pytest.fixture(autouse=True)
def coffre(tmp_path, monkeypatch):
    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())


def raw(person, path, data):
    headers = {**person.headers("POST", path, data), "Content-Type": "image/jpeg"}
    return person.client.post(path, content=data, headers=headers)


def setup(client, env):
    database, _ = env
    rep = Person(client, database, 611, REP)
    created = rep.create()
    assert created.status_code == 200, created.text
    return database, rep, created.json()["organization"]["id"]


def upload_all(rep, org, kinds=("rccm", "idnat", "nif")):
    ids = {}
    for kind in kinds:
        response = raw(rep, f"{ORGANIZATIONS}/{org}/documents", jpeg(trailing=GPS_MARK))
        assert response.status_code == 200, response.text
        ids[kind] = response.json()["file"]["id"]
    return ids


def submit(rep, org, documents, key="dossier-0001", manager=True, terms=None):
    payload = {"documents": documents, "representative_is_manager": manager}
    if terms is not None:
        payload["terms"] = terms
    return rep.send("POST", f"{ORGANIZATIONS}/{org}/dossier", payload, key=key)


def decide(browser, submission_id, body):
    return browser.post(f"{CONSOLE}/organization-submissions/{submission_id}/decision", json=body, headers=WRITE)


def test_the_representative_sends_the_dossier_once_even_if_sent_twice(client, env):
    database, rep, org = setup(client, env)
    documents = upload_all(rep, org)

    first = submit(rep, org, documents)
    again = submit(rep, org, documents)

    assert first.status_code == 200, first.text
    assert again.json() == first.json()
    dossier = first.json()["dossier"]
    assert dossier["organization_status"] == "pending_verification" and dossier["can_submit"] is False
    assert dossier["submission"]["documents"] == ["idnat", "nif", "rccm"]
    with database.SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(models.OrganizationSubmission)) == 1
    read = rep.get(f"{ORGANIZATIONS}/{org}/dossier")
    assert read.status_code == 200 and read.json()["dossier"]["submission"]["status"] == "submitted"
    assert not any("telegram" in key.lower() for key in walk_keys(read.json()))


def test_the_dossier_needs_a_key_and_a_signature_on_its_own_path(client, env):
    database, rep, org = setup(client, env)
    documents = upload_all(rep, org)
    payload = {"documents": documents, "representative_is_manager": True}

    no_key = rep.send("POST", f"{ORGANIZATIONS}/{org}/dossier", payload)
    other_path = rep.send("POST", f"{ORGANIZATIONS}/{org}/dossier", payload, key="dossier-0002",
                          signed_path=f"{ORGANIZATIONS}/{org + 1}/dossier")
    unsigned = client.post(f"{ORGANIZATIONS}/{org}/documents", content=jpeg(), headers=bearer(rep.tokens))

    assert no_key.status_code == 400
    assert other_path.status_code == 401
    assert unsigned.status_code == 400 and code(unsigned) == "invalid_timestamp"
    with database.SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(models.OrganizationSubmission)) == 0


def test_only_the_representative_sends_or_corrects(client, env):
    database, rep, org = setup(client, env)
    manager = Person(client, database, 612, MANAGER)
    invited = rep.invite(org, MANAGER, "manager", key="invitation-0001")
    assert manager.accept(org, invited.json()["member"]["id"]).status_code == 200

    sent = raw(manager, f"{ORGANIZATIONS}/{org}/documents", jpeg())
    changed = manager.send("PATCH", f"{ORGANIZATIONS}/{org}", {"commune": "Limete"})

    assert sent.status_code == 403 and code(sent) == "organization_forbidden"
    assert changed.status_code == 403 and code(changed) == "organization_forbidden"
    # Tout membre actif suit le dossier.
    assert manager.get(f"{ORGANIZATIONS}/{org}/dossier").json()["dossier"]["organization_status"] == "draft"


def test_a_pdf_is_refused(client, env):
    _, rep, org = setup(client, env)
    response = raw(rep, f"{ORGANIZATIONS}/{org}/documents", b"%PDF-1.7\n")
    assert response.status_code == 415 and code(response) == "unsupported_file_type"


def test_the_team_opens_the_documents_with_a_trace_and_approves(client, browser, env, admin, qr):
    database, rep, org = setup(client, env)
    documents = upload_all(rep, org)
    submission_id = submit(rep, org, documents).json()["dossier"]["submission"]["id"]
    connect(client, browser, env, admin, qr)

    assert browser.get(f"{CONSOLE}/team-summary").json()["waiting"]["organizations"] == 1
    [shown] = browser.get(f"{CONSOLE}/organization-submissions").json()["submissions"]
    assert shown["organization"]["legal_name"] == FIELDS["legal_name"] and shown["reference"] == f"ENT-{submission_id:05d}"
    opened = browser.get(f"{CONSOLE}/organization-submissions/{submission_id}/files/rccm")
    assert opened.status_code == 200 and opened.headers["content-type"] == "image/jpeg"
    assert GPS_MARK not in opened.content and opened.headers["cache-control"] == "no-store"
    detail = browser.get(f"{CONSOLE}/organization-submissions/{submission_id}").json()["submission"]
    assert [read["kind"] for read in detail["reads"]] == ["rccm"]
    # Jamais par les routes générales des fichiers.
    assert browser.get(f"{CONSOLE}/files/{documents['rccm']}").status_code == 404

    missing = decide(browser, submission_id, {"action": "approve", "checks": {**CHECKS, "name_matches": False}})
    assert missing.status_code == 422 and code(missing) == "checks_required"
    approved = decide(browser, submission_id, {"action": "approve", "checks": CHECKS})
    assert approved.status_code == 200 and approved.json()["submission"]["status"] == "approved"
    assert decide(browser, submission_id, {"action": "approve", "checks": CHECKS}).status_code == 200  # rejouée
    refused = decide(browser, submission_id, {"action": "reject", "reason_code": "other"})
    assert refused.status_code == 409 and code(refused) == "organization_submission_not_pending"

    organization = rep.get(f"{ORGANIZATIONS}/{org}").json()["organization"]
    assert organization["status"] == "verified" and organization["name_locked"] is True
    with database.SessionLocal() as session:
        events = session.query(models.Notification).filter_by(event_key=f"organization_approved:{submission_id}")
        assert events.count() == 1


def test_a_correction_reaches_the_app_with_the_team_message(client, browser, env, admin, qr):
    _, rep, org = setup(client, env)
    submission_id = submit(rep, org, upload_all(rep, org)).json()["dossier"]["submission"]["id"]
    connect(client, browser, env, admin, qr)

    without_reason = decide(browser, submission_id, {"action": "request_correction"})
    assert without_reason.status_code == 422 and code(without_reason) == "reason_required"
    asked = decide(browser, submission_id, {
        "action": "request_correction", "reason_code": "name_mismatch", "message": "Le RCCM dit SARL.",
    })
    assert asked.status_code == 200, asked.text

    dossier = rep.get(f"{ORGANIZATIONS}/{org}/dossier").json()["dossier"]
    assert dossier["can_submit"] is True
    assert (dossier["submission"]["reason_code"], dossier["submission"]["message"]) == ("name_mismatch", "Le RCCM dit SARL.")
    corrected = rep.send("PATCH", f"{ORGANIZATIONS}/{org}", {"legal_name": "Kasa Services SARL", "legal_form": "sarl"})
    assert corrected.status_code == 200 and corrected.json()["organization"]["legal_name"] == "Kasa Services SARL"
    again = submit(rep, org, upload_all(rep, org), key="dossier-0002")
    assert again.status_code == 200 and again.json()["dossier"]["submission"]["id"] != submission_id


@pytest.mark.conditions_reelles
def test_the_business_terms_are_ticked_with_the_dossier(client, env):
    database, _ = env
    with database.SessionLocal() as session:
        for key in ("cgu", "conditions_prestataires", "conditions_entreprises"):
            conditions.publish_version(session, key, "v1", f"Texte {key}")
        session.commit()
    rep = Person(client, database, 611, REP)
    with database.SessionLocal() as session:
        conditions.accept(session, rep.account_id, conditions.CLIENT, [{"document_key": "cgu", "version": "v1"}],
                          surface="app", language="fr")
        session.commit()
    org = rep.create().json()["organization"]["id"]
    documents = upload_all(rep, org)

    dossier = rep.get(f"{ORGANIZATIONS}/{org}/dossier").json()["dossier"]
    assert [item["document_key"] for item in dossier["terms_missing"]] == ["conditions_entreprises"]
    missing = submit(rep, org, documents)
    assert missing.status_code == 409 and code(missing) == "terms_not_accepted"
    terms = {"surface": "app", "documents": [{"document_key": "conditions_entreprises", "version": "v1"}]}
    sent = submit(rep, org, documents, key="dossier-0002", terms=terms)
    assert sent.status_code == 200, sent.text
    assert sent.json()["dossier"]["terms_missing"] == []
    with database.SessionLocal() as session:
        row = session.scalars(select(models.LegalAcceptance).where(models.LegalAcceptance.account_id == org)).one()
        assert (row.role, row.accepted_by_account_id) == ("organization", rep.account_id)
