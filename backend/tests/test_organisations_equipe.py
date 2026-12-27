"""Comptes entreprises, équipe (backend/app/organisations.py, PR 2) :
invitations, réponses, retraits, rôles et droits.

Règles vérifiées : seul le représentant gère l'équipe ; chaque action relit
le lien de membre sous verrou ; représentant et intervenant exigent une
identité acceptée ; une invitation s'éteint au bout de 14 jours ; un refus
n'écrit rien. Les demandes simultanées sont dans
test_organisations_postgres.py.
"""

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from backend.app import organisations
from backend.tests import profils_de_test
from backend.tests.test_organisations import FIELDS, NOW, db, refused  # noqa: F401 - fixture partagée

Organization = organisations.Organization
OrganizationMember = organisations.OrganizationMember
OrganizationEvent = organisations.OrganizationEvent
NexisAccount = organisations.NexisAccount
LATER = NOW + timedelta(hours=1)


def _phone(db, account_id, number):
    account = db.get(NexisAccount, account_id)
    account.phone_e164 = number
    account.phone_verified_at = NOW
    db.commit()
    return account_id


def verified(db, telegram_id, number):
    """Personne à l'identité acceptée, avec son numéro de connexion."""
    account_id = profils_de_test.provider(db, telegram_id, f"Personne {telegram_id}").account_id
    return _phone(db, account_id, number)


def unverified(db, telegram_id, number):
    return _phone(db, profils_de_test.client(db, telegram_id), number)


@pytest.fixture
def team(db):
    """Une entreprise, son représentant (vérifié) et quatre personnes."""
    people = {
        "rep": verified(db, 1, "+243810000001"),
        "ana": verified(db, 2, "+243810000002"),
        "ben": unverified(db, 3, "+243810000003"),
        "eva": verified(db, 4, "+243810000004"),
        "zoe": unverified(db, 5, "+243810000005"),
    }
    organization = organisations.create_organization(db, creator_account_id=people["rep"], now=NOW, **FIELDS)
    db.commit()
    return organization.account_id, people


def invite(db, org, actor, number, role, rights=None, now=LATER):
    member = organisations.invite_member(
        db, org, actor_account_id=actor, phone=number, role=role, rights=rights, now=now
    )
    db.commit()
    return member


def accept(db, org, member, person, now=LATER):
    result = organisations.respond_to_invitation(
        db, org, member.id, person_account_id=person, accept=True, now=now
    )
    db.commit()
    return result


def refused_here(db, code, action, *args, **kwargs):
    error = refused(code, action, db, *args, **kwargs)
    db.rollback()
    return error


def events(db, org):
    return [event.kind for event in db.scalars(select(OrganizationEvent).where(
        OrganizationEvent.organization_account_id == org).order_by(OrganizationEvent.id))]


def live_count(db, org):
    return db.scalar(select(func.count()).select_from(OrganizationMember).where(
        OrganizationMember.organization_account_id == org, OrganizationMember.status.in_(("invited", "active"))))


# --- Invitations --------------------------------------------------------------


def test_the_representative_invites_a_manager_who_accepts_with_the_rights_of_the_role(db, team):
    org, people = team

    invitation = invite(db, org, people["rep"], "+243 81 000 0002", "manager")
    member = accept(db, org, invitation, people["ana"])

    assert member.status == "active" and member.role == "manager"
    assert member.invited_by_account_id == people["rep"]
    assert organisations.effective_rights(member) == organisations.ROLE_DEFAULT_RIGHTS["manager"]
    assert events(db, org) == ["created", "member_invited", "invitation_accepted"]


def test_an_unknown_or_malformed_number_invites_nobody(db, team):
    org, people = team

    refused_here(db, "person_not_found", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243899999999", role="manager", now=LATER)
    refused_here(db, "invalid_phone", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="pas un numéro", role="manager", now=LATER)

    assert live_count(db, org) == 1


def test_only_the_representative_invites_and_a_refusal_writes_nothing(db, team):
    org, people = team
    accept(db, org, invite(db, org, people["rep"], "+243810000002", "manager"), people["ana"])
    before = events(db, org)

    refused_here(db, "organization_forbidden", organisations.invite_member, org,
                 actor_account_id=people["ana"], phone="+243810000004", role="worker", now=LATER)
    refused_here(db, "organization_forbidden", organisations.invite_member, org,
                 actor_account_id=people["eva"], phone="+243810000004", role="worker", now=LATER)

    assert events(db, org) == before
    assert live_count(db, org) == 2


def test_nobody_is_invited_twice_nor_invites_themselves(db, team):
    org, people = team
    invitation = invite(db, org, people["rep"], "+243810000002", "manager")

    refused_here(db, "already_invited", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000002", role="accountant", now=LATER)
    accept(db, org, invitation, people["ana"])
    refused_here(db, "already_member", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000002", role="accountant", now=LATER)
    refused_here(db, "cannot_invite_yourself", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000001", role="manager", now=LATER)


def test_a_worker_needs_an_accepted_identity_and_the_invitation_waits_for_it(db, team):
    org, people = team
    invitation = invite(db, org, people["rep"], "+243810000003", "worker")

    refused_here(db, "identity_not_verified", organisations.respond_to_invitation, org, invitation.id,
                 person_account_id=people["ben"], accept=True, now=LATER)
    assert db.get(OrganizationMember, invitation.id).status == "invited"

    profils_de_test.identite_acceptee(db, people["ben"])
    db.commit()
    assert accept(db, org, invitation, people["ben"]).status == "active"


def test_an_accountant_does_not_need_an_identity_check(db, team):
    org, people = team

    member = accept(db, org, invite(db, org, people["rep"], "+243810000003", "accountant"), people["ben"])

    assert member.status == "active"


def test_an_invitation_expires_after_14_days_and_can_be_sent_again(db, team):
    org, people = team
    first = invite(db, org, people["rep"], "+243810000002", "manager")
    expired_at = LATER + organisations.INVITATION_TTL

    refused_here(db, "invitation_expired", organisations.respond_to_invitation, org, first.id,
                 person_account_id=people["ana"], accept=True, now=expired_at)
    assert organisations.memberships(db, people["ana"], now=expired_at) == []

    second = invite(db, org, people["rep"], "+243810000002", "accountant", now=expired_at)

    old = db.get(OrganizationMember, first.id)
    assert old.status == "revoked" and old.revoked_reason == "expired"
    assert accept(db, org, second, people["ana"], now=expired_at).role == "accountant"


def test_only_the_invited_person_answers_and_only_once(db, team):
    org, people = team
    invitation = invite(db, org, people["rep"], "+243810000002", "manager")

    refused_here(db, "member_not_found", organisations.respond_to_invitation, org, invitation.id,
                 person_account_id=people["eva"], accept=True, now=LATER)
    declined = organisations.respond_to_invitation(
        db, org, invitation.id, person_account_id=people["ana"], accept=False, now=LATER
    )
    db.commit()
    assert declined.status == "declined"
    refused_here(db, "invitation_not_pending", organisations.respond_to_invitation, org, invitation.id,
                 person_account_id=people["ana"], accept=True, now=LATER)


def test_an_invitation_to_another_organization_is_not_answered_through_this_one(db, team):
    org, people = team
    other = organisations.create_organization(
        db, creator_account_id=people["eva"], now=NOW,
        **{**FIELDS, "legal_name": "Autre", "rccm": "R2", "idnat": "I2", "nif": "N2"},
    )
    db.commit()
    invitation = invite(db, other.account_id, people["eva"], "+243810000002", "manager")

    refused_here(db, "member_not_found", organisations.respond_to_invitation, org, invitation.id,
                 person_account_id=people["ana"], accept=True, now=LATER)


def test_invitations_are_capped(db, team, monkeypatch):
    org, people = team
    monkeypatch.setattr(organisations, "MAX_PENDING_INVITATIONS", 2)
    invite(db, org, people["rep"], "+243810000002", "manager")
    invite(db, org, people["rep"], "+243810000003", "accountant")

    refused_here(db, "too_many_invitations", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000004", role="worker", now=LATER)


# --- Retraits et départs --------------------------------------------------------


def test_a_removed_member_loses_every_right_at_once(db, team):
    org, people = team
    member = accept(db, org, invite(db, org, people["rep"], "+243810000002", "manager"), people["ana"])

    removed = organisations.remove_member(db, org, member.id, actor_account_id=people["rep"], now=LATER)
    db.commit()

    assert removed.status == "revoked" and removed.revoked_by_account_id == people["rep"]
    assert removed.revoked_reason == "removed"
    refused_here(db, "organization_forbidden", organisations.require_right, org, people["ana"],
                 organisations.SEE_MISSIONS)
    refused_here(db, "member_not_live", organisations.remove_member, org, member.id,
                 actor_account_id=people["rep"], now=LATER)


def test_cancelling_an_invitation_keeps_the_line(db, team):
    org, people = team
    invitation = invite(db, org, people["rep"], "+243810000002", "manager")

    organisations.remove_member(db, org, invitation.id, actor_account_id=people["rep"], now=LATER)
    db.commit()

    assert db.get(OrganizationMember, invitation.id).revoked_reason == "invitation_cancelled"
    refused_here(db, "invitation_not_pending", organisations.respond_to_invitation, org, invitation.id,
                 person_account_id=people["ana"], accept=True, now=LATER)


def test_the_representative_is_neither_removed_nor_leaves_nor_changes_role(db, team):
    org, people = team
    representative = organisations.active_member(db, org, people["rep"])

    refused_here(db, "representative_not_removable", organisations.remove_member, org, representative.id,
                 actor_account_id=people["rep"], now=LATER)
    refused_here(db, "representative_not_removable", organisations.leave_organization, org,
                 person_account_id=people["rep"], now=LATER)
    refused_here(db, "representative_role_fixed", organisations.change_member, org, representative.id,
                 actor_account_id=people["rep"], role="manager", now=LATER)


def test_a_member_leaves_and_cannot_come_back_alone(db, team):
    org, people = team
    accept(db, org, invite(db, org, people["rep"], "+243810000002", "manager"), people["ana"])

    member = organisations.leave_organization(db, org, person_account_id=people["ana"], now=LATER)
    db.commit()

    assert member.status == "revoked" and member.revoked_reason == "left"
    refused_here(db, "organization_forbidden", organisations.leave_organization, org,
                 person_account_id=people["ana"], now=LATER)
    assert "member_left" in events(db, org)


# --- Rôles et droits ------------------------------------------------------------


def test_the_representative_adapts_rights_and_resets_them(db, team):
    org, people = team
    member = accept(db, org, invite(db, org, people["rep"], "+243810000002", "accountant"), people["ana"])

    changed = organisations.change_member(
        db, org, member.id, actor_account_id=people["rep"], role="manager",
        rights=["see_missions", "see_missions"], now=LATER,
    )
    db.commit()
    assert changed.role == "manager" and changed.rights == ["see_missions"]
    assert organisations.effective_rights(changed) == {"see_missions"}

    reset = organisations.change_member(db, org, member.id, actor_account_id=people["rep"], role="manager", now=LATER)
    db.commit()
    assert reset.rights is None
    assert organisations.effective_rights(reset) == organisations.ROLE_DEFAULT_RIGHTS["manager"]
    assert events(db, org).count("member_changed") == 2


def test_rights_reserved_to_the_representative_are_never_given(db, team):
    org, people = team
    member = accept(db, org, invite(db, org, people["rep"], "+243810000002", "manager"), people["ana"])

    for right in ("withdraw", "manage_numbers", "manage_members"):
        refused_here(db, "right_not_editable", organisations.change_member, org, member.id,
                     actor_account_id=people["rep"], role="manager", rights=[right], now=LATER)
        refused_here(db, "right_not_editable", organisations.invite_member, org,
                     actor_account_id=people["rep"], phone="+243810000004", role="manager", rights=[right], now=LATER)
    refused_here(db, "unknown_right", organisations.change_member, org, member.id,
                 actor_account_id=people["rep"], role="manager", rights=["everything"], now=LATER)
    refused_here(db, "representative_role_fixed", organisations.change_member, org, member.id,
                 actor_account_id=people["rep"], role="representative", now=LATER)
    refused_here(db, "invalid_role", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000004", role="boss", now=LATER)


def test_an_unverified_member_does_not_become_a_worker(db, team):
    org, people = team
    member = accept(db, org, invite(db, org, people["rep"], "+243810000003", "accountant"), people["ben"])

    refused_here(db, "identity_not_verified", organisations.change_member, org, member.id,
                 actor_account_id=people["rep"], role="worker", now=LATER)
    assert db.get(OrganizationMember, member.id).role == "accountant"


def test_changing_nothing_writes_nothing(db, team):
    org, people = team
    member = accept(db, org, invite(db, org, people["rep"], "+243810000002", "manager"), people["ana"])
    before = events(db, org)

    organisations.change_member(db, org, member.id, actor_account_id=people["rep"], role="manager", now=LATER)
    db.commit()

    assert events(db, org) == before


# --- Représentant invité à la création ----------------------------------------


def test_another_person_can_be_invited_as_representative_at_creation(db):
    creator = verified(db, 1, "+243810000001")
    boss = verified(db, 2, "+243810000002")

    organization = organisations.create_organization(
        db, creator_account_id=creator, representative_phone="+243810000002", now=NOW, **FIELDS
    )
    db.commit()
    org = organization.account_id

    assert organisations.active_member(db, org, creator).role == "manager"
    refused_here(db, "organization_forbidden", organisations.invite_member, org,
                 actor_account_id=creator, phone="+243810000002", role="worker", now=LATER)
    invitation = organisations.memberships(db, boss, now=LATER)[0]
    assert invitation.role == "representative" and invitation.status == "invited"

    accept(db, org, invitation, boss)

    assert organisations.require_right(db, org, boss, organisations.MANAGE_MEMBERS).role == "representative"
    db.rollback()


def test_an_unverified_representative_waits_and_a_declined_one_is_replaced_by_the_creator(db):
    creator = verified(db, 1, "+243810000001")
    unknown = unverified(db, 2, "+243810000002")
    verified(db, 3, "+243810000003")
    organization = organisations.create_organization(
        db, creator_account_id=creator, representative_phone="+243810000002", now=NOW, **FIELDS
    )
    db.commit()
    org = organization.account_id
    invitation = organisations.memberships(db, unknown, now=LATER)[0]

    refused_here(db, "identity_not_verified", organisations.respond_to_invitation, org, invitation.id,
                 person_account_id=unknown, accept=True, now=LATER)
    refused_here(db, "representative_already_invited", organisations.invite_member, org,
                 actor_account_id=creator, phone="+243810000003", role="representative", now=LATER)
    organisations.respond_to_invitation(db, org, invitation.id, person_account_id=unknown, accept=False, now=LATER)
    db.commit()

    replacement = invite(db, org, creator, "+243810000003", "representative")

    assert replacement.role == "representative" and replacement.invited_by_account_id == creator


def test_the_representative_role_is_never_given_by_invitation_once_set(db, team):
    org, people = team

    refused_here(db, "representative_already_set", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000002", role="representative", now=LATER)


def test_the_creator_inviting_themselves_as_representative_stays_representative(db):
    creator = verified(db, 1, "+243810000001")

    organization = organisations.create_organization(
        db, creator_account_id=creator, representative_phone="+243810000001", now=NOW, **FIELDS
    )
    db.commit()

    assert organisations.active_member(db, organization.account_id, creator).role == "representative"


def test_an_unknown_representative_number_creates_nothing(db):
    creator = verified(db, 1, "+243810000001")

    refused_here(db, "person_not_found", organisations.create_organization, creator_account_id=creator,
                 representative_phone="+243899999999", now=NOW, **FIELDS)

    assert db.scalar(select(func.count()).select_from(Organization)) == 0


# --- Entreprise suspendue ou fermée ------------------------------------------------


def _set_status(db, org, status):
    organization = db.get(Organization, org)
    organization.status = status
    if status in ("verified", "suspended"):
        organization.verified_at = NOW
        organization.name_locked_at = NOW
    if status == "closed":
        organization.closed_at = NOW
    db.commit()


def test_a_suspended_organization_invites_nobody_but_can_still_remove(db, team):
    org, people = team
    member = accept(db, org, invite(db, org, people["rep"], "+243810000002", "manager"), people["ana"])
    pending = invite(db, org, people["rep"], "+243810000004", "worker")
    _set_status(db, org, "suspended")

    refused_here(db, "organization_suspended", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000003", role="accountant", now=LATER)
    refused_here(db, "organization_suspended", organisations.respond_to_invitation, org, pending.id,
                 person_account_id=people["eva"], accept=True, now=LATER)
    refused_here(db, "organization_suspended", organisations.change_member, org, member.id,
                 actor_account_id=people["rep"], role="accountant", now=LATER)
    organisations.remove_member(db, org, member.id, actor_account_id=people["rep"], now=LATER)
    db.commit()


def test_a_closed_organization_accepts_nothing_and_is_not_readable(db, team):
    org, people = team
    pending = invite(db, org, people["rep"], "+243810000002", "manager")
    _set_status(db, org, "closed")

    refused_here(db, "organization_closed", organisations.invite_member, org,
                 actor_account_id=people["rep"], phone="+243810000003", role="accountant", now=LATER)
    refused_here(db, "organization_closed", organisations.respond_to_invitation, org, pending.id,
                 person_account_id=people["ana"], accept=True, now=LATER)
    refused_here(db, "organization_forbidden", organisations.readable_member, org, people["rep"])
