"""Comptes entreprises, socle (backend/app/organisations.py) et contraintes de
la base.

Les contraintes sont vérifiées en écrivant directement des états interdits :
elles tiennent même si le code se trompait. Classes prises dans
`organisations` lui-même (d'autres fichiers rechargent `backend.app.models`).
"""

from datetime import datetime

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.app import ledger, organisations
from backend.app.models import AdminRole, ChannelIdentity, Device, ProviderProfile
from backend.tests import profils_de_test

NexisAccount = organisations.NexisAccount
Organization = organisations.Organization
OrganizationMember = organisations.OrganizationMember
OrganizationEvent = organisations.OrganizationEvent
Refused = organisations.OrganizationRefused
NOW = datetime(2026, 12, 25, 9, 0, 0)


@pytest.fixture
def db(backend_db_url):
    engine = create_engine(backend_db_url, future=True)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    NexisAccount.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    profils_de_test.ensure_catalogue(session)
    session.commit()
    yield session
    session.close()
    engine.dispose()


def verified_person(db, telegram_id=1):
    return profils_de_test.provider(db, telegram_id, f"Personne {telegram_id}").account_id


def unverified_person(db, telegram_id=2):
    return profils_de_test.client(db, telegram_id)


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


def create(db, creator, **changes):
    fields = {**FIELDS, **changes}
    organization = organisations.create_organization(db, creator_account_id=creator, now=NOW, **fields)
    db.commit()
    return organization


def refused(code, action, *args, **kwargs):
    with pytest.raises(Refused) as raised:
        action(*args, **kwargs)
    assert raised.value.code == code
    return raised.value


def refused_creation(db, code, creator, **changes):
    refused(code, organisations.create_organization, db, creator_account_id=creator, now=NOW, **{**FIELDS, **changes})
    db.rollback()


def integrity_error(db, *rows):
    with pytest.raises(IntegrityError):
        for row in rows:
            db.add(row)
        db.flush()
    db.rollback()


# --- Création ---------------------------------------------------------------


def test_a_verified_person_creates_a_draft_organization_and_is_its_representative(db):
    person = verified_person(db)

    organization = create(db, person)

    account = db.get(NexisAccount, organization.account_id)
    assert account.kind == "organization"
    assert account.phone_e164 is None
    assert organization.status == "draft"
    assert organization.name_key == "kasa services"
    assert (organization.rccm, organization.idnat, organization.nif) == (FIELDS["rccm"], FIELDS["idnat"], FIELDS["nif"])
    assert organization.verified_at is None and organization.name_locked_at is None
    members = db.scalars(select(OrganizationMember)).all()
    assert [(m.person_account_id, m.role, m.status) for m in members] == [(person, "representative", "active")]
    events = db.scalars(select(OrganizationEvent)).all()
    assert [(e.kind, e.actor_account_id) for e in events] == [("created", person)]


def test_the_organization_wallet_is_its_own_account_and_starts_empty(db):
    person = verified_person(db)
    organization = create(db, person)

    assert ledger.balance(db, ledger.WALLET, organization.account_id, "USD") == 0
    assert organization.account_id != person


def test_a_person_never_verified_cannot_create_an_organization(db):
    person = unverified_person(db)

    refused_creation(db, "representative_not_verified", person)

    assert db.scalar(select(func.count()).select_from(Organization)) == 0
    assert db.scalar(select(func.count()).select_from(NexisAccount).where(NexisAccount.kind == "organization")) == 0


def test_a_client_whose_identity_was_accepted_creates_an_organization(db, monkeypatch):
    person = unverified_person(db)
    accepted = {person}
    monkeypatch.setattr(organisations.identite, "personne_verifiee", lambda _db, account_id: account_id in accepted)

    organization = create(db, person)

    assert organization.created_by_account_id == person


def test_a_provider_whose_identity_was_withdrawn_is_not_a_verified_person(db):
    from backend.app import identite

    person = verified_person(db)
    profils_de_test.admin(db, 900)
    db.commit()
    identite.grant_reviewer(db, 900, "revue des identités")
    reviewer = ledger.account_id_for(db, ledger.TELEGRAM, 900)
    submission = identite.latest_submission(db, person)
    identite.decide(
        db, submission_id=submission.id, reviewer_account_id=reviewer, action="revoke",
        reason_code="other", reason_text="Pièce signalée volée.",
    )
    db.commit()
    assert db.get(ProviderProfile, person).is_suspended

    refused_creation(db, "representative_not_verified", person)


def test_an_organization_cannot_create_an_organization(db):
    organization = create(db, verified_person(db))

    refused_creation(db, "person_not_found", organization.account_id, legal_name="Autre", rccm="R2", idnat="I2", nif="N2")


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"legal_name": "   "}, "missing_name"),
        ({"legal_name": "SARLU"}, "invalid_name"),
        ({"legal_name": "x" * 201}, "invalid_name"),
        ({"legal_form": "cooperative"}, "invalid_legal_form"),
        ({"activity": "everything"}, "invalid_activity"),
        ({"rccm": ""}, "missing_rccm"),
        ({"idnat": "--"}, "invalid_idnat"),
        ({"nif": None}, "invalid_nif"),
        ({"commune": "Paris"}, "unknown_commune"),
        ({"email": "pas-une-adresse"}, "invalid_email"),
        ({"email": "a@b"}, "invalid_email"),
    ],
)
def test_incomplete_or_invalid_requests_are_refused_without_writing(db, changes, code):
    person = verified_person(db)

    refused_creation(db, code, person, **changes)

    assert db.scalar(select(func.count()).select_from(Organization)) == 0


def test_email_is_optional(db):
    organization = create(db, verified_person(db), email=None)

    assert organization.email is None


# --- Nom protégé (décision du 28/11) ----------------------------------------


@pytest.mark.parametrize(
    "name", ["NexisHub", "Nexis Hub Services", "NEXIS-HUB SARL", "Les amis de Nexis", "Néxis Plomberie"]
)
def test_names_of_nexishub_are_reserved(db, name):
    refused_creation(db, "name_reserved", verified_person(db), legal_name=name)


@pytest.mark.parametrize("same_name", ["KASA SERVICES", "Kasa  Services SARL", "kasa-services", "Kasa Sérvices Ets"])
def test_the_same_name_written_differently_is_taken(db, same_name):
    create(db, verified_person(db, 1))

    refused_creation(db, "name_taken", verified_person(db, 3), legal_name=same_name, rccm="R2", idnat="I2", nif="N2")


@pytest.mark.parametrize(
    ("field", "same_value"),
    [("rccm", "cd kng rccm 24 b 01234"), ("idnat", "01H4900N12345K"), ("nif", "a1234567b")],
)
def test_legal_numbers_are_unique_once_normalised(db, field, same_value):
    create(db, verified_person(db, 1))
    other = {"legal_name": "Autre entreprise", "rccm": "R2", "idnat": "I2", "nif": "N2", field: same_value}

    refused_creation(db, f"{field}_taken", verified_person(db, 3), **other)


@pytest.mark.parametrize("released", ["rejected", "closed"])
def test_a_rejected_or_closed_organization_releases_its_name_and_numbers(db, released):
    first = create(db, verified_person(db, 1))
    first.status = released
    first.closed_at = NOW if released == "closed" else None
    db.commit()

    again = create(db, verified_person(db, 3))

    assert again.name_key == first.name_key


def test_the_database_refuses_two_live_organizations_with_the_same_name(db):
    first = create(db, verified_person(db, 1))
    account = NexisAccount(kind="organization")
    db.add(account)
    db.flush()

    integrity_error(
        db,
        Organization(
            account_id=account.id,
            legal_name="Kasa",
            name_key=first.name_key,
            legal_form="sarl",
            activity="provides",
            rccm="X",
            rccm_key="X",
            idnat="Y",
            idnat_key="Y",
            nif="Z",
            nif_key="Z",
            commune="Gombe",
            status="draft",
            created_by_account_id=first.created_by_account_id,
            created_at=NOW,
            updated_at=NOW,
        ),
    )


# --- La base ne laisse jamais une entreprise se connecter --------------------


def organization_account(db):
    return create(db, verified_person(db)).account_id


def test_an_organization_account_can_never_have_a_channel_identity(db):
    organization = organization_account(db)

    integrity_error(db, ChannelIdentity(account_id=organization, channel="telegram", external_id="999"))
    integrity_error(
        db, ChannelIdentity(account_id=organization, account_kind="organization", channel="telegram", external_id="999")
    )


def test_an_organization_account_can_never_have_a_device(db):
    organization = organization_account(db)

    for kind in ("person", "organization"):
        integrity_error(
            db,
            Device(
                account_id=organization,
                account_kind=kind,
                platform="ios",
                public_key="k",
                key_thumbprint="t" * 64,
                attestation="unverified",
                app_version="1.0",
                money_unlocked_at=NOW,
                created_at=NOW,
            ),
        )


def test_an_organization_account_can_never_be_admin(db):
    organization = organization_account(db)

    for kind in ("person", "organization"):
        integrity_error(db, AdminRole(account_id=organization, account_kind=kind, granted_at=NOW, granted_reason="x"))


def test_an_organization_account_never_has_a_login_phone(db):
    organization = db.get(NexisAccount, organization_account(db))
    organization.phone_e164 = "+243810000009"
    organization.phone_verified_at = NOW

    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_an_organization_row_can_only_point_to_an_organization_account(db):
    person = verified_person(db)

    integrity_error(
        db,
        Organization(
            account_id=person,
            legal_name="Moi",
            name_key="moi",
            legal_form="sarl",
            activity="provides",
            rccm="X",
            rccm_key="X",
            idnat="Y",
            idnat_key="Y",
            nif="Z",
            nif_key="Z",
            commune="Gombe",
            status="draft",
            created_by_account_id=person,
            created_at=NOW,
            updated_at=NOW,
        ),
    )


def test_a_member_is_always_a_person(db):
    organization = organization_account(db)
    other = create(db, verified_person(db, 5), legal_name="Autre", rccm="R2", idnat="I2", nif="N2").account_id

    integrity_error(
        db,
        OrganizationMember(
            organization_account_id=organization, person_account_id=other, role="manager", status="invited", invited_at=NOW
        ),
    )


def test_existing_people_stay_people(db):
    person = verified_person(db)

    assert db.get(NexisAccount, person).kind == "person"
    identity = db.scalar(select(ChannelIdentity).where(ChannelIdentity.account_id == person))
    assert identity.account_kind == "person"


# --- Membres : garanties de la base -----------------------------------------


def member(organization, person, role="manager", status="invited", **fields):
    values = {"responded_at": NOW} if status in ("active", "declined") else {}
    if status == "revoked":
        values = {"revoked_at": NOW, "revoked_reason": "départ"}
    values.update(fields)
    return OrganizationMember(
        organization_account_id=organization,
        person_account_id=person,
        role=role,
        status=status,
        invited_at=NOW,
        **values,
    )


def test_the_database_refuses_two_active_representatives(db):
    organization = organization_account(db)
    other = verified_person(db, 7)

    integrity_error(db, member(organization, other, role="representative", status="active"))


def test_the_database_refuses_two_pending_representative_invitations(db):
    organization = organization_account(db)
    db.add(member(organization, verified_person(db, 7), role="representative"))
    db.commit()

    integrity_error(db, member(organization, verified_person(db, 8), role="representative"))


def test_a_person_has_only_one_live_link_per_organization(db):
    organization = organization_account(db)
    person = verified_person(db, 7)
    db.add(member(organization, person))
    db.commit()

    integrity_error(db, member(organization, person, role="worker", status="active"))


def test_a_declined_or_revoked_link_allows_a_new_invitation(db):
    organization = organization_account(db)
    person = verified_person(db, 7)
    db.add(member(organization, person, status="declined"))
    db.add(member(organization, person, status="revoked"))
    db.add(member(organization, person))
    db.commit()

    assert db.scalar(select(func.count()).select_from(OrganizationMember).where(OrganizationMember.person_account_id == person)) == 3


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "invited", "responded_at": NOW},
        {"status": "active"},
        {"status": "revoked", "revoked_at": NOW},
        {"status": "active", "responded_at": NOW, "revoked_at": NOW, "revoked_reason": "x"},
        {"status": "member"},
        {"role": "owner"},
    ],
)
def test_the_database_refuses_inconsistent_member_states(db, fields):
    organization = organization_account(db)
    values = {"role": "manager", "status": "invited", **fields}

    integrity_error(
        db,
        OrganizationMember(
            organization_account_id=organization,
            person_account_id=verified_person(db, 7),
            invited_at=NOW,
            **values,
        ),
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "verified"},
        {"status": "draft", "verified_at": NOW, "name_locked_at": NOW},
        {"status": "verified", "verified_at": NOW},
        {"status": "closed"},
        {"status": "draft", "closed_at": NOW},
        {"status": "archived"},
    ],
)
def test_the_database_refuses_inconsistent_organization_states(db, fields):
    organization = db.get(Organization, organization_account(db))
    for name, value in fields.items():
        setattr(organization, name, value)

    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


# --- Droits -----------------------------------------------------------------


def active(role, rights=None):
    return OrganizationMember(role=role, status="active", rights=rights)


def test_default_rights_follow_the_role():
    assert organisations.effective_rights(active("representative")) == frozenset(organisations.RIGHTS)
    assert organisations.effective_rights(active("manager")) == {"see_missions", "see_balance", "see_team", "assign_missions"}
    assert organisations.effective_rights(active("accountant")) == {"see_missions", "see_balance", "see_team"}
    assert organisations.effective_rights(active("worker")) == frozenset()


@pytest.mark.parametrize("role", ["manager", "accountant", "worker"])
def test_withdrawing_members_and_numbers_stay_with_the_representative(role):
    rights = organisations.effective_rights(active(role, rights=list(organisations.RIGHTS)))

    assert rights.isdisjoint(organisations.REPRESENTATIVE_ONLY_RIGHTS)


def test_the_representative_adapts_editable_rights_per_person():
    worker = active("worker", rights=["see_missions"])
    manager = active("manager", rights=["see_team"])

    assert organisations.effective_rights(worker) == {"see_missions"}
    assert organisations.effective_rights(manager) == {"see_team"}


def test_a_member_who_is_not_active_has_no_right():
    for status in ("invited", "declined", "revoked"):
        assert organisations.effective_rights(OrganizationMember(role="representative", status=status)) == frozenset()


@pytest.mark.parametrize(
    ("role", "rights", "code"),
    [
        ("representative", ["see_team"], "representative_rights_fixed"),
        ("manager", ["withdraw"], "right_not_editable"),
        ("worker", ["manage_members"], "right_not_editable"),
        ("worker", ["fly"], "unknown_right"),
    ],
)
def test_adapted_rights_are_checked(role, rights, code):
    refused(code, organisations.checked_rights, role, rights)


def test_adapted_rights_are_kept_sorted_without_duplicates():
    assert organisations.checked_rights("worker", ["see_team", "see_missions", "see_team"]) == ["see_missions", "see_team"]
    assert organisations.checked_rights("worker", None) is None


def test_require_right_rereads_the_member(db):
    representative = verified_person(db)
    organization = create(db, representative).account_id
    worker = verified_person(db, 7)
    db.add(member(organization, worker, role="worker", status="active"))
    db.commit()

    assert organisations.require_right(db, organization, representative, "withdraw").role == "representative"
    db.rollback()
    refused("organization_forbidden", organisations.require_right, db, organization, worker, "see_balance")
    db.rollback()
    refused("organization_forbidden", organisations.require_right, db, organization, verified_person(db, 9), "see_team")
    db.rollback()

    link = db.scalar(select(OrganizationMember).where(OrganizationMember.person_account_id == representative))
    link.status, link.revoked_at, link.revoked_reason = "revoked", NOW, "départ"
    db.commit()
    refused("organization_forbidden", organisations.require_right, db, organization, representative, "withdraw")


def test_require_right_refuses_a_closed_organization(db):
    representative = verified_person(db)
    organization = create(db, representative)
    organization.status, organization.closed_at = "closed", NOW
    db.commit()

    refused("organization_closed", organisations.require_right, db, organization.account_id, representative, "see_team")


def test_name_keys():
    assert organisations.name_key("  Kasa   Services SARLU ") == "kasa services"
    assert organisations.name_key("Élec & Fils Ets") == "elec fils"
    assert organisations.name_key("SA") == ""
    assert organisations.legal_number_key("cd/kng-rccm 24") == "CDKNGRCCM24"
