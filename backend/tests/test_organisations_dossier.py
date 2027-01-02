"""Comptes entreprises, dossier (backend/app/organisations.py, PR 3) : photos
des documents (RCCM, IDNAT, NIF, pouvoir), envoi à l'équipe, conditions des
entreprises acceptées au nom de l'entreprise, décision dans la console.

Règles vérifiées : seul le représentant envoie ; un document n'appartient
qu'à un dossier et n'est accepté que de son entreprise, dans les 24 heures ;
le pouvoir est exigé quand le représentant n'est pas le gérant ; la décision
est humaine (contrôles cochés, raison obligatoire pour une correction ou un
refus), rejouable sans effet, jamais prise par un membre de l'entreprise ;
chaque ouverture d'un document est inscrite avant la lecture. Les demandes
simultanées sont dans test_organisations_postgres.py.
"""

from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app import conditions, fichiers, organisations
from backend.app.models import LegalAcceptance, Notification
from backend.tests.identite_fichiers_de_test import GPS_MARK, jpeg
from backend.tests.test_organisations import FIELDS, NOW, db  # noqa: F401 - fixture partagée
from backend.tests.test_organisations_equipe import accept, invite, unverified, verified

Organization = organisations.Organization
OrganizationSubmission = organisations.OrganizationSubmission
OrganizationSubmissionFile = organisations.OrganizationSubmissionFile
OrganizationFileRead = organisations.OrganizationFileRead
StoredFile = organisations.StoredFile
LATER = NOW + timedelta(hours=1)
CHECKS = {"documents_readable": True, "name_matches": True, "numbers_match": True}


@pytest.fixture(autouse=True)
def coffre(tmp_path, monkeypatch):
    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())


@pytest.fixture
def company(db):
    """Une entreprise en brouillon, son représentant, un responsable et une
    personne de l'équipe NexisHub (sans lien avec l'entreprise)."""
    rep = verified(db, 1, "+243810000001")
    manager = verified(db, 2, "+243810000002")
    reviewer = verified(db, 9, "+243810000009")
    organization = organisations.create_organization(db, creator_account_id=rep, now=NOW, **FIELDS)
    db.commit()
    org = organization.account_id
    accept(db, org, invite(db, org, rep, "+243810000002", "manager"), manager)
    return {"org": org, "rep": rep, "manager": manager, "reviewer": reviewer}


def upload(db, org, actor, data=None):
    stored = organisations.store_document(db, org, actor_account_id=actor, data=data or jpeg(), now=LATER)
    db.commit()
    return stored.id


def documents(db, org, actor, *, mandate=False):
    kinds = ("rccm", "idnat", "nif") + (("mandate",) if mandate else ())
    return {kind: upload(db, org, actor) for kind in kinds}


def submit(db, company, docs=None, *, manager=True, now=LATER, **kwargs):
    docs = docs if docs is not None else documents(db, company["org"], company["rep"], mandate=not manager)
    submission = organisations.submit_dossier(
        db, company["org"], actor_account_id=company["rep"], documents=docs,
        representative_is_manager=manager, now=now, **kwargs,
    )
    db.commit()
    return submission


def decide(db, company, submission, action, now=LATER, **kwargs):
    decided = organisations.decide_dossier(
        db, submission_id=submission.id, reviewer_account_id=company["reviewer"], action=action, now=now, **kwargs
    )
    db.commit()
    return decided


def refused_here(db, code, call, /, *args, **kwargs):
    with pytest.raises(organisations.OrganizationRefused) as raised:
        call(*args, **kwargs)
    db.rollback()
    assert raised.value.code == code
    return raised.value


def notifications_of(db, account_id):
    return db.scalars(select(Notification.message_key).where(Notification.recipient_account_id == account_id)).all()


# --- Documents ---------------------------------------------------------------


def test_a_document_is_cleaned_encrypted_and_belongs_to_the_organization(db, company):
    file_id = upload(db, company["org"], company["rep"], jpeg(trailing=GPS_MARK))

    stored = db.get(StoredFile, file_id)
    assert stored.owner_account_id == company["org"]
    assert stored.purpose == "organization_document" and stored.content_type == "image/jpeg"
    data = fichiers.read(stored)
    assert GPS_MARK not in data and b"Exif" not in data
    assert GPS_MARK not in fichiers._path(file_id).read_bytes()
    # Jamais par les routes générales des fichiers : seulement par le dossier.
    assert fichiers.journaled_only(stored)


def test_only_the_representative_sends_documents(db, company):
    refused_here(db, "organization_forbidden", organisations.store_document, db, company["org"],
                 actor_account_id=company["manager"], data=jpeg(), now=LATER)
    stranger = unverified(db, 7, "+243810000007")
    refused_here(db, "organization_forbidden", organisations.store_document, db, company["org"],
                 actor_account_id=stranger, data=jpeg(), now=LATER)
    documents_count = select(func.count()).select_from(StoredFile).where(StoredFile.purpose == "organization_document")
    assert db.scalar(documents_count) == 0


@pytest.mark.parametrize(
    "data,code", [(b"", "empty_file"), (b"%PDF-1.7 pas une image", "unsupported_file_type")]
)
def test_an_empty_or_non_jpeg_document_is_refused(db, company, data, code):
    refused_here(db, code, organisations.store_document, db, company["org"],
                 actor_account_id=company["rep"], data=data, now=LATER)


def test_a_too_large_document_is_refused(db, company):
    big = b"\xff\xd8\xff" + b"0" * organisations.MAX_DOCUMENT_BYTES
    error = refused_here(db, "file_too_large", organisations.store_document, db, company["org"],
                         actor_account_id=company["rep"], data=big, now=LATER)
    assert error.http_status == 413


# --- Envoi du dossier ----------------------------------------------------------


def test_the_representative_submits_and_the_organization_waits_for_the_team(db, company):
    submission = submit(db, company)

    organization = db.get(Organization, company["org"])
    assert organization.status == "pending_verification" and organization.verified_at is None
    assert submission.status == "submitted" and submission.representative_is_manager is True
    assert set(organisations.submission_files(db, submission.id)) == {"rccm", "idnat", "nif"}
    kinds = [event.kind for event in organisations.events(db, company["org"])]
    assert kinds[0] == "dossier_submitted" and kinds.count("document_uploaded") == 3
    status = organisations.dossier_status(db, company["org"])
    assert status["can_submit"] is False and status["submission"]["status"] == "submitted"


def test_a_representative_who_is_not_the_manager_joins_a_mandate(db, company):
    docs = documents(db, company["org"], company["rep"])
    refused_here(db, "mandate_required", organisations.submit_dossier, db, company["org"],
                 actor_account_id=company["rep"], documents=docs, representative_is_manager=False, now=LATER)
    docs["mandate"] = upload(db, company["org"], company["rep"])
    # Un pouvoir n'a pas de sens pour le gérant lui-même.
    refused_here(db, "invalid_files", organisations.submit_dossier, db, company["org"],
                 actor_account_id=company["rep"], documents=docs, representative_is_manager=True, now=LATER)

    submission = submit(db, company, docs, manager=False)
    assert "mandate" in organisations.submission_files(db, submission.id)


def test_only_the_representative_submits(db, company):
    docs = documents(db, company["org"], company["rep"])
    refused_here(db, "organization_forbidden", organisations.submit_dossier, db, company["org"],
                 actor_account_id=company["manager"], documents=docs, representative_is_manager=True, now=LATER)
    assert db.get(Organization, company["org"]).status == "draft"


def test_a_document_of_another_organization_or_a_reused_one_is_refused(db, company):
    other = organisations.create_organization(
        db, creator_account_id=company["manager"], now=NOW,
        **{**FIELDS, "legal_name": "Autre SARL", "rccm": "R-2", "idnat": "I-2", "nif": "N-2"},
    )
    db.commit()
    foreign = upload(db, other.account_id, company["manager"])
    docs = documents(db, company["org"], company["rep"])
    for bad in ({**docs, "nif": foreign}, {**docs, "nif": docs["rccm"]}, {**docs, "nif": "0" * 32}):
        refused_here(db, "invalid_files", organisations.submit_dossier, db, company["org"],
                     actor_account_id=company["rep"], documents=bad, representative_is_manager=True, now=LATER)

    first = submit(db, company, docs)
    decide(db, company, first, "request_correction", reason_code="unreadable_document")
    # Après la correction, un document du premier dossier ne repart pas.
    again = {**documents(db, company["org"], company["rep"]), "rccm": docs["rccm"]}
    refused_here(db, "invalid_files", organisations.submit_dossier, db, company["org"],
                 actor_account_id=company["rep"], documents=again, representative_is_manager=True, now=LATER)


def test_a_document_older_than_24_hours_must_be_sent_again(db, company):
    docs = documents(db, company["org"], company["rep"])
    db.get(StoredFile, docs["idnat"]).created_at = LATER - organisations.UNATTACHED_DOCUMENT_TTL - timedelta(minutes=1)
    db.commit()
    refused_here(db, "invalid_files", organisations.submit_dossier, db, company["org"],
                 actor_account_id=company["rep"], documents=docs, representative_is_manager=True, now=LATER)


def test_nothing_changes_while_the_team_reviews(db, company):
    submit(db, company)
    refused_here(db, "dossier_not_editable", organisations.store_document, db, company["org"],
                 actor_account_id=company["rep"], data=jpeg(), now=LATER)
    refused_here(db, "dossier_not_editable", organisations.update_details, db, company["org"],
                 actor_account_id=company["rep"], changes={"legal_name": "Nouveau nom SARL"}, now=LATER)
    assert db.scalar(select(func.count()).select_from(OrganizationSubmission)) == 1


def test_a_representative_whose_identity_was_withdrawn_cannot_submit(db, company, monkeypatch):
    docs = documents(db, company["org"], company["rep"])
    monkeypatch.setattr(organisations.identite, "personne_verifiee", lambda db, account_id: False)
    refused_here(db, "identity_not_verified", organisations.submit_dossier, db, company["org"],
                 actor_account_id=company["rep"], documents=docs, representative_is_manager=True, now=LATER)


# --- Décision de l'équipe --------------------------------------------------------


def test_approval_needs_every_check_and_locks_the_name(db, company):
    submission = submit(db, company)
    refused_here(db, "checks_required", organisations.decide_dossier, db, submission_id=submission.id,
                 reviewer_account_id=company["reviewer"], action="approve",
                 checks={**CHECKS, "numbers_match": False}, now=LATER)

    decided = decide(db, company, submission, "approve", checks=CHECKS)

    organization = db.get(Organization, company["org"])
    assert decided.status == "approved" and decided.decided_by_account_id == company["reviewer"]
    assert organization.status == "verified" and organization.verified_at == LATER == organization.name_locked_at
    assert "organization_verified" in notifications_of(db, company["rep"])
    refused_here(db, "dossier_not_editable", organisations.update_details, db, company["org"],
                 actor_account_id=company["rep"], changes={"legal_name": "Autre nom SARL"}, now=LATER)


def test_with_a_mandate_the_team_also_checks_it(db, company):
    submission = submit(db, company, manager=False)
    refused_here(db, "checks_required", organisations.decide_dossier, db, submission_id=submission.id,
                 reviewer_account_id=company["reviewer"], action="approve", checks=CHECKS, now=LATER)
    decide(db, company, submission, "approve", checks={**CHECKS, "mandate_valid": True})
    assert db.get(Organization, company["org"]).status == "verified"


def test_a_correction_then_a_new_dossier(db, company):
    first = submit(db, company)
    refused_here(db, "reason_required", organisations.decide_dossier, db, submission_id=first.id,
                 reviewer_account_id=company["reviewer"], action="request_correction", now=LATER)
    decide(db, company, first, "request_correction", reason_code="name_mismatch", message="Le RCCM dit « Kasa Services SARL ».")

    status = organisations.dossier_status(db, company["org"])
    assert status["organization_status"] == "correction_requested" and status["can_submit"] is True
    assert status["submission"]["reason_code"] == "name_mismatch"
    assert status["submission"]["message"] == "Le RCCM dit « Kasa Services SARL »."
    assert "organization_correction_requested" in notifications_of(db, company["rep"])

    organisations.update_details(
        db, company["org"], actor_account_id=company["rep"],
        changes={"legal_name": "Kasa Services SARL", "legal_form": "sarl"}, now=LATER,
    )
    db.commit()
    second = submit(db, company)
    assert second.id != first.id and db.get(OrganizationSubmission, first.id).status == "correction_requested"
    decide(db, company, second, "approve", checks=CHECKS)
    organization = db.get(Organization, company["org"])
    assert organization.legal_name == "Kasa Services SARL" and organization.status == "verified"


def test_a_rejection_frees_the_name_and_the_numbers(db, company):
    submission = submit(db, company)
    decide(db, company, submission, "reject", reason_code="suspected_fraud")

    assert db.get(Organization, company["org"]).status == "rejected"
    assert "organization_rejected" in notifications_of(db, company["rep"])
    # Le nom et les numéros sont libres pour une autre entreprise.
    organisations.create_organization(db, creator_account_id=company["reviewer"], now=LATER, **FIELDS)
    db.commit()


def test_the_same_decision_twice_changes_nothing_and_another_is_refused(db, company):
    submission = submit(db, company)
    decide(db, company, submission, "approve", checks=CHECKS)
    again = decide(db, company, submission, "approve", checks=CHECKS, now=LATER + timedelta(hours=1))
    assert again.decided_at == LATER
    assert notifications_of(db, company["rep"]).count("organization_verified") == 1
    refused_here(db, "organization_submission_not_pending", organisations.decide_dossier, db,
                 submission_id=submission.id, reviewer_account_id=company["reviewer"], action="reject",
                 reason_code="other", now=LATER)
    assert db.get(Organization, company["org"]).status == "verified"


def test_a_member_of_the_organization_does_not_decide(db, company):
    submission = submit(db, company)
    for member in (company["rep"], company["manager"]):
        refused_here(db, "reviewer_is_member", organisations.decide_dossier, db, submission_id=submission.id,
                     reviewer_account_id=member, action="approve", checks=CHECKS, now=LATER)
    assert db.get(OrganizationSubmission, submission.id).status == "submitted"


def test_opening_a_document_is_written_before_it_is_read(db, company, monkeypatch):
    submission = submit(db, company)

    def broken(_stored):
        raise fichiers.FileRefused("file_missing", 500)

    with monkeypatch.context() as patched:
        patched.setattr(fichiers, "read", broken)
        refused_here(db, "file_missing", organisations.read_document, db, submission_id=submission.id,
                     kind="rccm", reader_account_id=company["reviewer"], now=LATER)
    stored, data = organisations.read_document(
        db, submission_id=submission.id, kind="nif", reader_account_id=company["reviewer"], now=LATER
    )
    assert data == fichiers.read(stored)
    reads = organisations.file_reads(db, submission.id)
    assert len(reads) == 2 and {read.reader_account_id for read in reads} == {company["reviewer"]}
    refused_here(db, "file_not_found", organisations.read_document, db, submission_id=submission.id,
                 kind="mandate", reader_account_id=company["reviewer"], now=LATER)


# --- Corrections des informations ------------------------------------------------


def test_details_keep_the_same_rules_as_at_creation(db, company):
    other = organisations.create_organization(
        db, creator_account_id=company["reviewer"], now=NOW,
        **{**FIELDS, "legal_name": "Autre SARL", "rccm": "R-2", "idnat": "I-2", "nif": "N-2"},
    )
    db.commit()
    org, rep = company["org"], company["rep"]
    refused_here(db, "name_taken", organisations.update_details, db, org, actor_account_id=rep,
                 changes={"legal_name": "AUTRE sarl"}, now=LATER)
    refused_here(db, "nif_taken", organisations.update_details, db, org, actor_account_id=rep,
                 changes={"nif": "n 2"}, now=LATER)
    refused_here(db, "name_reserved", organisations.update_details, db, org, actor_account_id=rep,
                 changes={"legal_name": "Nexis Hub Services"}, now=LATER)
    refused_here(db, "invalid_request", organisations.update_details, db, org, actor_account_id=rep,
                 changes={"status": "verified"}, now=LATER)
    refused_here(db, "organization_forbidden", organisations.update_details, db, org,
                 actor_account_id=company["manager"], changes={"commune": "Limete"}, now=LATER)
    assert other.status == "draft"

    # Les mêmes valeurs : rien n'est écrit au journal.
    before = len(organisations.events(db, org))
    organisations.update_details(db, org, actor_account_id=rep, changes={"legal_name": FIELDS["legal_name"]}, now=LATER)
    db.commit()
    assert len(organisations.events(db, org)) == before


# --- Effacement des documents jamais envoyés ------------------------------------


def test_documents_never_joined_to_a_dossier_are_erased_after_24_hours(db, company):
    stray = documents(db, company["org"], company["rep"])  # jamais envoyés
    submission = submit(db, company)
    attached = set(organisations.submission_files(db, submission.id))
    for file_id in stray.values():
        db.get(StoredFile, file_id).created_at = NOW
    for stored in organisations.submission_files(db, submission.id).values():
        stored.created_at = NOW
    db.commit()

    assert organisations.purge_documents(db, now=NOW + timedelta(hours=23)) == 0
    assert organisations.purge_documents(db, now=NOW + timedelta(hours=25)) == 3
    assert organisations.purge_documents(db, now=NOW + timedelta(hours=26)) == 0
    for file_id in stray.values():
        stored = db.get(StoredFile, file_id)
        assert stored.deleted_at is not None and stored.sha256 is None
        assert not fichiers._path(file_id).exists()
    assert {kind for kind, stored in organisations.submission_files(db, submission.id).items() if stored.deleted_at is None} == attached


# --- Conditions des entreprises ----------------------------------------------------


def _publish(db, key, version="v1"):
    conditions.publish_version(db, key, version, f"Texte {key} {version}", effective_at=NOW - timedelta(days=1), now=NOW - timedelta(days=1))
    db.commit()


@pytest.mark.conditions_reelles
def test_the_representative_accepts_the_business_terms_for_the_organization(db, company):
    docs = documents(db, company["org"], company["rep"])
    with pytest.raises(conditions.ConditionsError) as unavailable:
        submit(db, company, docs)
    db.rollback()
    assert unavailable.value.code == "terms_unavailable"

    _publish(db, "conditions_entreprises")
    with pytest.raises(conditions.ConditionsError) as missing:
        submit(db, company, docs)
    db.rollback()
    assert missing.value.code == "terms_not_accepted"
    assert [item["document_key"] for item in missing.value.missing] == ["conditions_entreprises"]
    assert db.get(Organization, company["org"]).status == "draft"

    terms = {"surface": "app", "documents": [{"document_key": "conditions_entreprises", "version": "v1"}]}
    submit(db, company, docs, terms=terms, channel="app", language="ln")

    row = db.scalars(select(LegalAcceptance).where(LegalAcceptance.account_id == company["org"])).one()
    assert row.role == "organization" and row.accepted_by_account_id == company["rep"]
    assert row.surface == "app" and row.language == "ln"
    assert organisations.dossier_status(db, company["org"])["terms_missing"] == []
    # Jamais au nom d'une personne : les conditions d'une personne n'en parlent pas.
    assert conditions.organization_missing(db, company["rep"]) != []


@pytest.mark.conditions_reelles
def test_the_business_terms_cannot_be_ticked_through_a_person_role(db, company):
    for key in ("cgu", "conditions_prestataires", "conditions_entreprises"):
        _publish(db, key)
    with pytest.raises(conditions.ConditionsError) as error:
        conditions.accept(db, company["rep"], conditions.CLIENT,
                          [{"document_key": "conditions_entreprises", "version": "v1"}], surface="app", language="fr")
    assert error.value.code == "invalid_terms"
    state = conditions.status(db, company["rep"])
    assert set(state["by_role"]) == {"client", "provider"}
    assert all(item["document_key"] != "conditions_entreprises" for items in state["by_role"].values() for item in items)


def test_the_database_keeps_who_ticked_for_an_organization(db, company):
    _publish(db, "conditions_entreprises")
    version = conditions.current_version(db, "conditions_entreprises")
    db.add(LegalAcceptance(account_id=company["org"], version_id=version.id, role="organization",
                           surface="app", language="fr", accepted_at=NOW))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(LegalAcceptance(account_id=company["rep"], version_id=version.id, role="client",
                           surface="app", language="fr", accepted_at=NOW, accepted_by_account_id=company["rep"]))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_the_database_refuses_an_incoherent_decision_and_a_second_pending_dossier(db, company):
    submission = submit(db, company)
    db.get(OrganizationSubmission, submission.id).status = "rejected"
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(OrganizationSubmission(organization_account_id=company["org"], status="submitted",
                                  submitted_by_account_id=company["rep"], submitted_at=LATER,
                                  representative_is_manager=True))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    file_id = next(iter(organisations.submission_files(db, submission.id).values())).id
    other = OrganizationSubmission(organization_account_id=company["org"], status="approved",
                                   submitted_by_account_id=company["rep"], submitted_at=LATER,
                                   representative_is_manager=True, decided_at=LATER,
                                   decided_by_account_id=company["reviewer"])
    db.add(other)
    db.flush()
    db.add(OrganizationSubmissionFile(submission_id=other.id, kind="rccm", file_id=file_id))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
