"""Comptes entreprises sur un vrai Postgres : migration c0e1a2b3d4f5 sur une
base qui a déjà des personnes, retour arrière, et demandes simultanées.

Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de
test (base neuve créée pour chaque test).
"""

import os
import threading
from datetime import datetime

import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.app import organisations
from backend.tests import profils_de_test
from backend.tests.test_app_devices_migration import alembic

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "c0e1a2b3d4f5"
PREVIOUS = "f1e2d3c4b5a6"
NOW = datetime(2026, 12, 25, 9, 0, 0)

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


def run(engine, sql, **params):
    with engine.begin() as connection:
        return connection.execute(text(sql), params)


def _person_with_identity_device_and_admin(engine):
    account = run(
        engine, "INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id"
    ).scalar_one()
    run(
        engine,
        "INSERT INTO channel_identities (account_id, channel, external_id, verified_at, created_at)"
        " VALUES (:a, 'telegram', '42', now(), now())",
        a=account,
    )
    run(
        engine,
        "INSERT INTO devices (account_id, platform, public_key, key_thumbprint, attestation, app_version,"
        " money_unlocked_at, created_at) VALUES (:a, 'ios', 'k', :t, 'unverified', '1.0', now(), now())",
        a=account,
        t="a" * 64,
    )
    run(
        engine,
        "INSERT INTO admin_roles (account_id, granted_at, granted_reason) VALUES (:a, now(), 'équipe')",
        a=account,
    )
    return account


# --- Migration ----------------------------------------------------------------


def test_existing_rows_become_people_and_the_downgrade_restores_the_schema(engine):
    alembic("upgrade", PREVIOUS)
    account = _person_with_identity_device_and_admin(engine)

    alembic("upgrade", REVISION)

    assert run(engine, "SELECT kind FROM accounts WHERE id = :a", a=account).scalar_one() == "person"
    for table in ("channel_identities", "devices", "admin_roles"):
        assert run(engine, f"SELECT account_kind FROM {table} WHERE account_id = :a", a=account).scalar_one() == "person"
    assert {"organizations", "organization_members", "organization_events"} <= set(inspect(engine).get_table_names())

    alembic("downgrade", PREVIOUS)

    assert "organizations" not in inspect(engine).get_table_names()
    assert "kind" not in {column["name"] for column in inspect(engine).get_columns("accounts")}
    assert run(engine, "SELECT count(*) FROM channel_identities WHERE account_id = :a", a=account).scalar_one() == 1

    alembic("upgrade", "head")


def test_the_database_refuses_a_login_for_an_organization_after_migration(engine):
    alembic("upgrade", REVISION)
    organization = run(
        engine,
        "INSERT INTO accounts (roles, language, created_at, kind) VALUES ('[]', 'fr', now(), 'organization') RETURNING id",
    ).scalar_one()

    with pytest.raises(IntegrityError):
        run(
            engine,
            "INSERT INTO channel_identities (account_id, channel, external_id, verified_at, created_at)"
            " VALUES (:a, 'telegram', '43', now(), now())",
            a=organization,
        )
    with pytest.raises(IntegrityError):
        run(
            engine,
            "INSERT INTO admin_roles (account_id, granted_at, granted_reason) VALUES (:a, now(), 'x')",
            a=organization,
        )


def test_the_downgrade_is_refused_once_an_organization_exists(engine):
    alembic("upgrade", REVISION)
    run(engine, "INSERT INTO accounts (roles, language, created_at, kind) VALUES ('[]', 'fr', now(), 'organization')")

    with pytest.raises(RuntimeError, match="compte\\(s\\) entreprise"):
        alembic("downgrade", PREVIOUS)

    assert run(engine, "SELECT count(*) FROM accounts WHERE kind = 'organization'").scalar_one() == 1


# --- Demandes simultanées -------------------------------------------------------


@pytest.fixture
def sessions(engine):
    organisations.NexisAccount.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        profils_de_test.ensure_catalogue(db)
        db.commit()
    return factory


def _together(count, work):
    barrier = threading.Barrier(count)
    results = [None] * count

    def worker(index):
        barrier.wait()
        try:
            results[index] = work(index)
        except Exception as error:  # noqa: BLE001 - le résultat est examiné par le test
            results[index] = error

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def test_two_simultaneous_requests_for_the_same_name_create_one_organization(sessions):
    with sessions() as db:
        people = [profils_de_test.provider(db, 100 + index, f"P{index}").account_id for index in range(4)]

    def create(index):
        with sessions() as db:
            organisations.create_organization(
                db,
                creator_account_id=people[index],
                legal_name="Kasa Services" if index % 2 else "KASA SERVICES SARL",
                legal_form="sarl",
                activity="provides",
                rccm=f"R{index}",
                idnat=f"I{index}",
                nif=f"N{index}",
                commune="Gombe",
                now=NOW,
            )
            db.commit()
            return "created"

    results = _together(len(people), create)

    assert results.count("created") == 1
    refusals = [result for result in results if result != "created"]
    assert all(isinstance(result, organisations.OrganizationRefused) for result in refusals), refusals
    assert {result.code for result in refusals} == {"name_taken"}
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(organisations.Organization)) == 1
        # Aucun compte entreprise orphelin : la création est tout ou rien.
        kinds = select(func.count()).select_from(organisations.NexisAccount).where(
            organisations.NexisAccount.kind == "organization"
        )
        assert db.scalar(kinds) == 1


def test_two_simultaneous_representatives_are_refused_by_the_database(sessions):
    with sessions() as db:
        founder = profils_de_test.provider(db, 200, "Fondateur").account_id
        organization = organisations.create_organization(
            db,
            creator_account_id=founder,
            legal_name="Kasa",
            legal_form="sarl",
            activity="provides",
            rccm="R",
            idnat="I",
            nif="N",
            commune="Gombe",
            now=NOW,
        ).account_id
        link = db.scalar(select(organisations.OrganizationMember))
        link.status, link.revoked_at, link.revoked_reason = "revoked", NOW, "changement"
        db.commit()
        candidates = [profils_de_test.provider(db, 201 + index, f"C{index}").account_id for index in range(3)]

    def activate(index):
        with sessions() as db:
            db.add(
                organisations.OrganizationMember(
                    organization_account_id=organization,
                    person_account_id=candidates[index],
                    role="representative",
                    status="active",
                    invited_at=NOW,
                    responded_at=NOW,
                )
            )
            db.commit()
            return "active"

    results = _together(len(candidates), activate)

    assert results.count("active") == 1
    assert all(isinstance(result, IntegrityError) for result in results if result != "active")


# --- Équipe : demandes simultanées (PR 2) ------------------------------------------


def _phone(db, account_id, number):
    account = db.get(organisations.NexisAccount, account_id)
    account.phone_e164 = number
    account.phone_verified_at = NOW
    db.commit()
    return account_id


def _organization_with_rep(db, telegram_id=300):
    rep = _phone(db, profils_de_test.provider(db, telegram_id, "Représentant").account_id, "+243810000300")
    organization = organisations.create_organization(
        db, creator_account_id=rep, legal_name="Kasa", legal_form="sarl", activity="provides",
        rccm="R", idnat="I", nif="N", commune="Gombe", now=NOW,
    )
    db.commit()
    return organization.account_id, rep


def test_the_same_person_invited_three_times_at_once_has_one_invitation(sessions):
    with sessions() as db:
        org, rep = _organization_with_rep(db)
        _phone(db, profils_de_test.provider(db, 301, "Ana").account_id, "+243810000301")

    def invite(_index):
        with sessions() as db:
            organisations.invite_member(
                db, org, actor_account_id=rep, phone="+243810000301", role="manager", now=NOW
            )
            db.commit()
            return "invited"

    results = _together(3, invite)

    assert results.count("invited") == 1, results
    assert {result.code for result in results if result != "invited"} == {"already_invited"}
    with sessions() as db:
        invited = select(func.count()).select_from(organisations.OrganizationMember).where(
            organisations.OrganizationMember.status == "invited"
        )
        assert db.scalar(invited) == 1


def test_a_removal_at_the_same_time_as_the_acceptance_always_ends_removed(sessions):
    """Retrait de l'invitation et acceptation au même instant : quel que soit
    l'ordre, la personne finit hors de l'entreprise, sans état à moitié écrit."""
    with sessions() as db:
        org, rep = _organization_with_rep(db)
        ana = _phone(db, profils_de_test.provider(db, 301, "Ana").account_id, "+243810000301")
        invitation = organisations.invite_member(
            db, org, actor_account_id=rep, phone="+243810000301", role="manager", now=NOW
        )
        db.commit()
        member_id = invitation.id

    def act(index):
        with sessions() as db:
            if index == 0:
                organisations.remove_member(db, org, member_id, actor_account_id=rep, now=NOW)
            else:
                organisations.respond_to_invitation(db, org, member_id, person_account_id=ana, accept=True, now=NOW)
            db.commit()
            return "done"

    results = _together(2, act)

    assert results[0] == "done", results
    assert results[1] == "done" or results[1].code == "invitation_not_pending", results
    with sessions() as db:
        member = db.get(organisations.OrganizationMember, member_id)
        assert member.status == "revoked"
        assert organisations.active_member(db, org, ana) is None


# --- Dossier (PR 3) ----------------------------------------------------------------


@pytest.fixture
def coffre(tmp_path, monkeypatch):
    from backend.app import fichiers

    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())


def _documents(db, org, rep):
    from backend.tests.identite_fichiers_de_test import jpeg

    ids = {}
    for kind in ("rccm", "idnat", "nif"):
        ids[kind] = organisations.store_document(db, org, actor_account_id=rep, data=jpeg(), now=NOW).id
        db.commit()
    return ids


def test_two_dossiers_sent_at_once_make_one(sessions, coffre):
    """Deux envois du même dossier au même instant (deux téléphones, deux
    clés) : un seul dossier, l'autre refusé, aucun document en double."""
    with sessions() as db:
        org, rep = _organization_with_rep(db)
        docs = _documents(db, org, rep)

    def send(_index):
        with sessions() as db:
            organisations.submit_dossier(
                db, org, actor_account_id=rep, documents=docs, representative_is_manager=True, now=NOW
            )
            db.commit()
            return "sent"

    results = _together(3, send)

    assert results.count("sent") == 1, results
    assert {result.code for result in results if result != "sent"} <= {"dossier_not_editable", "invalid_files"}
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(organisations.OrganizationSubmission)) == 1
        assert db.scalar(select(func.count()).select_from(organisations.OrganizationSubmissionFile)) == 3


def test_two_decisions_at_once_leave_one(sessions, coffre):
    """Une personne vérifie, une autre refuse au même instant : une seule
    décision tient, l'entreprise et le dossier disent la même chose."""
    with sessions() as db:
        org, rep = _organization_with_rep(db)
        docs = _documents(db, org, rep)
        submission = organisations.submit_dossier(
            db, org, actor_account_id=rep, documents=docs, representative_is_manager=True, now=NOW
        )
        db.commit()
        submission_id = submission.id
        reviewers = [profils_de_test.provider(db, 400 + index, f"Équipe {index}").account_id for index in range(2)]

    def act(index):
        with sessions() as db:
            if index == 0:
                organisations.decide_dossier(
                    db, submission_id=submission_id, reviewer_account_id=reviewers[0], action="approve",
                    checks={name: True for name in organisations.APPROVAL_CHECKS}, now=NOW,
                )
            else:
                organisations.decide_dossier(
                    db, submission_id=submission_id, reviewer_account_id=reviewers[1], action="reject",
                    reason_code="other", now=NOW,
                )
            db.commit()
            return "decided"

    results = _together(2, act)

    assert results.count("decided") == 1, results
    [other] = [result for result in results if result != "decided"]
    assert other.code == "organization_submission_not_pending"
    with sessions() as db:
        submission = db.get(organisations.OrganizationSubmission, submission_id)
        organization = db.get(organisations.Organization, org)
        expected = {"approved": "verified", "rejected": "rejected"}[submission.status]
        assert organization.status == expected
