"""Vérification d'identité d'une personne (backend/app/identite.py) :
fichiers contrôlés et nettoyés, coffre à part, envoi depuis un téléphone
vérifié seulement, dossier idempotent, décision humaine d'un vérificateur
dédié, lecture journalisée, effacement aux durées prévues sauf blocage
légal. Décisions de Ben du 25/12/2026."""

import json
from datetime import datetime, timedelta
from itertools import count

import pytest
from cryptography.exceptions import InvalidTag

from backend.app import fichiers, identite, identite_formats, models
from backend.tests import profils_de_test
from backend.tests.identite_fichiers_de_test import GPS_MARK, VIDEO_PLACE, jpeg, mp4
from backend.tests.test_app_admin_api import ADMIN_TELEGRAM_ID, admin  # noqa: F401 (fixtures)
from backend.tests.test_app_public_api import API, Phone, alerts, attest, bearer, client, env, login, signed_post  # noqa: F401
from backend.tests.test_console import CONSOLE, WRITE, browser, connect, qr  # noqa: F401 (fixtures)

PERSON_TELEGRAM_ID = 701
_nonces = count()
_keys = count()


def nonce():
    return f"nonce-identite-{next(_nonces):020d}"


def key():
    return f"cle-identite-{next(_keys):010d}"


@pytest.fixture(autouse=True)
def coffres(tmp_path, monkeypatch):
    """Deux coffres distincts, deux clés distinctes, comme en ligne."""
    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())
    monkeypatch.setenv("IDENTITY_FILES_DIR", str(tmp_path / "identite"))
    monkeypatch.setenv("IDENTITY_FILES_ENCRYPTION_KEY", fichiers.new_key())


# --- Formats -------------------------------------------------------------------------


def test_a_jpeg_loses_every_metadata_but_keeps_its_image():
    original = jpeg(trailing=b"\xff\xd8image-cachee" + GPS_MARK)
    cleaned = identite_formats.clean_jpeg(original)

    assert GPS_MARK not in cleaned and b"Exif" not in cleaned and b"xmpmeta" not in cleaned
    assert b"image-cachee" not in cleaned and cleaned.endswith(b"\xff\xd9")
    assert b"JFIF" in cleaned and b"ICC_PROFILE" in cleaned
    image = original[original.index(b"\xff\xda"):original.index(b"\xff\xd9") + 2]
    assert cleaned.endswith(image), "les octets de l'image ne sont pas réencodés"
    assert identite_formats.clean_jpeg(cleaned) == cleaned


@pytest.mark.parametrize(
    "data,code",
    [
        (b"\x89PNG\r\n\x1a\n" + bytes(40), "unsupported_file_type"),
        (jpeg()[:200], "invalid_image"),
        (jpeg(width=100, height=80), "image_size_invalid"),
        (jpeg(width=6000, height=4000), "image_size_invalid"),
        (mp4(), "unsupported_file_type"),
    ],
)
def test_anything_but_a_well_formed_jpeg_is_refused(data, code):
    with pytest.raises(identite_formats.FormatRefused) as refused:
        identite_formats.clean_jpeg(data)
    assert refused.value.code == code


def test_a_video_keeps_its_size_and_frames_but_loses_its_place():
    original = mp4(duration_ms=8_400)
    video = identite_formats.inspect_mp4(original)

    assert video.duration_ms == 8_400
    assert len(video.data) == len(original), "les positions des images ne bougent pas"
    assert VIDEO_PLACE not in video.data and b"iPhone 15" not in video.data and b"ISO6709" not in video.data
    assert b"images-de-la-video" in video.data and b"free" in video.data


@pytest.mark.parametrize(
    "data,code",
    [
        (mp4(sound=True), "video_has_sound"),
        (mp4(duration_ms=30_000), "video_duration_invalid"),
        (mp4(duration_ms=400), "video_duration_invalid"),
        (mp4(width=3840, height=2160), "video_size_invalid"),
        (mp4(fragmented=True), "invalid_video"),
        (mp4(videos=2), "invalid_video"),
        (mp4()[:-30], "invalid_video"),
        (jpeg(), "unsupported_file_type"),
    ],
)
def test_a_video_with_sound_too_long_or_malformed_is_refused(data, code):
    with pytest.raises(identite_formats.FormatRefused) as refused:
        identite_formats.inspect_mp4(data)
    assert refused.value.code == code


# --- Coffre à part ---------------------------------------------------------------------


def test_identity_files_live_in_their_own_safe_with_their_own_key(env, monkeypatch):
    database, _ = env
    with database.SessionLocal() as session:
        account_id = profils_de_test.client(session, PERSON_TELEGRAM_ID)
        stored = identite.store_file(session, account_id, "identity_recto", jpeg())
        session.commit()
        on_disk = fichiers._path(stored.id, fichiers.IDENTITE)
        assert on_disk.is_file() and not fichiers._path(stored.id).exists()
        assert GPS_MARK not in fichiers.read(stored)
        with pytest.raises(InvalidTag):
            fichiers._decrypt(stored.id, on_disk.read_bytes(), fichiers.PHOTOS)

    monkeypatch.setenv("IDENTITY_FILES_ENCRYPTION_KEY", fichiers.os.environ["FILES_ENCRYPTION_KEY"])
    with pytest.raises(fichiers.StorageNotConfigured, match="différente"):
        fichiers._key(fichiers.IDENTITE)


# --- Envoi depuis l'app -------------------------------------------------------------------


def person(client, database, telegram_id=PERSON_TELEGRAM_ID, *, attested=True, profile=True):
    phone = Phone()
    tokens = login(client, database, phone, telegram_id=telegram_id, number=f"+24381{telegram_id:07d}")
    if profile:
        with database.SessionLocal() as session:
            profils_de_test.client(session, telegram_id, first_name="Grâce Mbala")
    if attested:
        attest(database, tokens)
    return tokens, phone


def upload(client, tokens, phone, usage, data):
    return signed_post(client, tokens, phone, f"{API}/me/identity-files/{usage}", data, nonce=nonce())


def submit(client, tokens, phone, payload, idempotency_key=None):
    body = json.dumps(payload).encode()
    path = f"{API}/me/identity-submissions"
    from backend.tests.test_app_public_api import app_sessions  # noqa: PLC0415

    timestamp = str(int((datetime.utcnow() - app_sessions._EPOCH).total_seconds()))
    value = nonce()
    message = app_sessions.request_message(
        method="POST", path=path, body=body, timestamp=timestamp, nonce=value, access_token=tokens["access_token"]
    )
    headers = {
        **bearer(tokens),
        "Content-Type": "application/json",
        "X-Request-Timestamp": timestamp,
        "X-Request-Nonce": value,
        "X-Request-Signature": phone.sign(message),
        "Idempotency-Key": idempotency_key or key(),
    }
    return client.post(path, content=body, headers=headers)


def files(client, tokens, phone, *, verso=True):
    ids = {}
    for usage, data in (("recto", jpeg()), ("verso", jpeg()), ("video", mp4())):
        if usage == "verso" and not verso:
            continue
        response = upload(client, tokens, phone, usage, data)
        assert response.status_code == 200, response.text
        ids[usage] = response.json()["file"]["id"]
    return ids


def dossier(ids, document_type="voter_card", turns=("left", "right")):
    return {
        "document_type": document_type,
        "recto_file_id": ids["recto"],
        "verso_file_id": ids.get("verso"),
        "video_file_id": ids["video"],
        "head_turns": list(turns),
    }


def submitted(client, database, telegram_id=PERSON_TELEGRAM_ID):
    tokens, phone = person(client, database, telegram_id)
    response = submit(client, tokens, phone, dossier(files(client, tokens, phone)))
    assert response.status_code == 200, response.text
    return tokens, phone, response.json()["submission"]["id"]


def test_only_a_phone_verified_by_apple_or_google_sends_identity_files(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database, attested=False)

    refused = upload(client, tokens, phone, "recto", jpeg())
    assert refused.status_code == 403 and refused.json()["detail"] == {"code": "device_not_attested"}

    attest(database, tokens)
    assert upload(client, tokens, phone, "recto", jpeg()).status_code == 200
    with database.SessionLocal() as session:
        assert session.query(models.StoredFile).count() == 1


def test_an_unsigned_or_replayed_upload_is_refused(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)

    unsigned = client.post(f"{API}/me/identity-files/recto", content=jpeg(), headers=bearer(tokens))
    assert unsigned.status_code in (400, 401)
    same = nonce()
    first = signed_post(client, tokens, phone, f"{API}/me/identity-files/recto", jpeg(), nonce=same)
    again = signed_post(client, tokens, phone, f"{API}/me/identity-files/recto", jpeg(), nonce=same)
    assert first.status_code == 200 and again.status_code == 409
    assert upload(client, tokens, phone, "selfie", jpeg()).status_code == 404


@pytest.mark.parametrize(
    "usage,data,status,code",
    [
        ("recto", b"\x89PNG\r\n\x1a\n" + bytes(100), 415, "unsupported_file_type"),
        ("video", mp4(sound=True), 422, "video_has_sound"),
        ("video", mp4(duration_ms=40_000), 422, "video_duration_invalid"),
        ("recto", jpeg() + bytes(identite.MAX_IMAGE_BYTES), 413, "file_too_large"),
    ],
)
def test_wrong_files_are_refused_and_nothing_is_kept(client, env, alerts, usage, data, status, code):
    database, _ = env
    tokens, phone = person(client, database)

    response = upload(client, tokens, phone, usage, data)

    assert response.status_code == status and response.json()["detail"] == {"code": code}
    with database.SessionLocal() as session:
        assert session.query(models.StoredFile).count() == 0


def test_a_dossier_is_deposited_once_whatever_the_retries(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    ids = files(client, tokens, phone)
    retry_key = key()

    first = submit(client, tokens, phone, dossier(ids), retry_key)
    again = submit(client, tokens, phone, dossier(ids), retry_key)

    assert first.status_code == 200, first.text
    assert again.json() == first.json()
    assert submit(client, tokens, phone, dossier(ids, turns=("right", "left")), retry_key).status_code == 409
    with database.SessionLocal() as session:
        [row] = session.query(models.IdentitySubmission).all()
        assert (row.status, row.head_turns, row.video_duration_ms) == ("submitted", "left,right", 8_000)
        assert row.attestation_source == "google_play_integrity" and row.app_version == "1.2.0"
        alert = session.query(models.Notification).filter_by(event_key=f"admin_identity_pending:{row.id}").count()
        assert alert >= 1 or not session.query(models.AdminRole).count()

    status = client.get(f"{API}/me/identity", headers=bearer(tokens)).json()
    assert status["verified"] is False and status["submission"]["status"] == "submitted"


@pytest.mark.parametrize(
    "change,code",
    [
        ({"document_type": "passport"}, "verso_not_allowed"),
        ({"verso_file_id": None}, "verso_required"),
        ({"recto_file_id": "0" * 32}, "invalid_files"),
    ],
)
def test_a_dossier_must_match_its_document(client, env, alerts, change, code):
    database, _ = env
    tokens, phone = person(client, database)
    payload = {**dossier(files(client, tokens, phone)), **change}

    response = submit(client, tokens, phone, payload)

    assert response.status_code == 422 and response.json()["detail"] == {"code": code}


def test_a_passport_has_only_its_photo_page(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    ids = files(client, tokens, phone, verso=False)

    assert submit(client, tokens, phone, dossier(ids, "passport")).status_code == 200


def test_files_of_someone_else_or_already_used_are_refused(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    other_tokens, other_phone = person(client, database, telegram_id=702)
    mine = files(client, tokens, phone)
    theirs = files(client, other_tokens, other_phone)

    stolen = submit(client, tokens, phone, {**dossier(mine), "video_file_id": theirs["video"]})
    assert stolen.json()["detail"] == {"code": "invalid_files"}
    swapped = submit(client, tokens, phone, {**dossier(mine), "recto_file_id": mine["verso"], "verso_file_id": mine["recto"]})
    assert swapped.json()["detail"] == {"code": "invalid_files"}, "chaque fichier garde l'usage de son envoi"
    reused = submit(client, other_tokens, other_phone, {**dossier(theirs), "recto_file_id": mine["recto"]})
    assert reused.json()["detail"] == {"code": "invalid_files"}


def test_a_new_dossier_replaces_the_one_still_pending(client, env, alerts):
    database, _ = env
    tokens, phone, first_id = submitted(client, database)

    second = submit(client, tokens, phone, dossier(files(client, tokens, phone)))

    assert second.status_code == 200
    with database.SessionLocal() as session:
        first = session.get(models.IdentitySubmission, first_id)
        assert first.status == "superseded" and first.superseded_at is not None
        assert [event.action for event in identite.events(session, first_id)] == ["submitted", "superseded"]


def test_a_person_without_a_profile_has_no_name_to_compare(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database, profile=False)

    response = submit(client, tokens, phone, dossier(files(client, tokens, phone)))

    assert response.status_code == 409 and response.json()["detail"] == {"code": "profile_required"}


def test_at_most_three_dossiers_a_day(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    for _ in range(3):
        assert submit(client, tokens, phone, dossier(files(client, tokens, phone, verso=False), "passport")).status_code == 200
    with database.SessionLocal() as session:
        account_id = session.query(models.IdentitySubmission).first().account_id
        session.query(models.StoredFile).update({"created_at": datetime.utcnow() - timedelta(hours=2)})
        session.commit()
    ids = files(client, tokens, phone, verso=False)
    response = submit(client, tokens, phone, dossier(ids, "passport"))
    assert response.status_code == 429 and response.json()["detail"] == {"code": "too_many_submissions"}
    assert account_id


# --- Revue par l'équipe -------------------------------------------------------------------


def reviewer(database, telegram_id=ADMIN_TELEGRAM_ID):
    with database.SessionLocal() as session:
        identite.grant_reviewer(session, telegram_id, "vérificatrice désignée")


CHECKS = {name: True for name in identite.APPROVAL_CHECKS}


def decide(browser, submission_id, body):
    return browser.post(f"{CONSOLE}/identity-submissions/{submission_id}/decision", json=body, headers=WRITE)


def test_only_an_identity_reviewer_sees_and_opens_a_dossier(client, browser, env, admin, qr):
    database, _ = env
    _, _, submission_id = submitted(client, database)
    connect(client, browser, env, admin, qr)

    assert browser.get(f"{CONSOLE}/identity-submissions").status_code == 403
    assert browser.get(f"{CONSOLE}/identity-submissions/{submission_id}/files/recto").status_code == 403
    assert browser.get(f"{CONSOLE}/me").json()["identity_reviewer"] is False
    assert browser.get(f"{CONSOLE}/team-summary").json()["waiting"]["identities"] == 1

    reviewer(database)
    [shown] = browser.get(f"{CONSOLE}/identity-submissions").json()["submissions"]
    assert (shown["person_name"], shown["status"], shown["head_turns"]) == ("Grâce Mbala", "submitted", ["left", "right"])
    video = browser.get(f"{CONSOLE}/identity-submissions/{submission_id}/files/video")
    assert video.status_code == 200 and video.headers["content-type"] == "video/mp4"
    assert VIDEO_PLACE not in video.content and video.headers["cache-control"] == "no-store"
    with database.SessionLocal() as session:
        [read] = identite.reads(session, submission_id)
        assert read.channel == "console" and read.reader_account_id == session.query(models.AdminRole).one().account_id
        recto_id = session.get(models.IdentitySubmission, submission_id).recto_file_id
    detail = browser.get(f"{CONSOLE}/identity-submissions/{submission_id}").json()["submission"]
    assert detail["reads"][0]["usage"] == "video"
    # Jamais par les routes générales des fichiers.
    assert browser.get(f"{CONSOLE}/files/{recto_id}").status_code == 404


def test_the_reviewer_role_needs_an_active_admin(env):
    database, _ = env
    from backend.app import admins

    with database.SessionLocal() as session:
        profils_de_test.client(session, 990)
        with pytest.raises(admins.AdminError):
            identite.grant_reviewer(session, 990, "pas admin")
        admins.grant(session, 990, "admin")
        role = identite.grant_reviewer(session, 990, "désignée")
        assert identite.is_reviewer(session, role.account_id)
        admins.revoke(session, 990, "départ")
        assert not identite.is_reviewer(session, role.account_id), "le rôle ne vaut que pour un admin actif"


def test_approving_needs_the_four_checks_and_makes_the_person_verified(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone, submission_id = submitted(client, database)
    reviewer(database)
    connect(client, browser, env, admin, qr)

    missing = decide(browser, submission_id, {"action": "approve", "checks": {**CHECKS, "head_turns_done": False}})
    assert missing.status_code == 422 and missing.json()["detail"] == {"code": "checks_required"}
    approved = decide(browser, submission_id, {"action": "approve", "checks": CHECKS})
    assert approved.status_code == 200 and approved.json()["submission"]["status"] == "approved"
    assert decide(browser, submission_id, {"action": "approve", "checks": CHECKS}).status_code == 200  # rejouée
    assert decide(browser, submission_id, {"action": "reject", "reason_code": "other"}).status_code == 409

    with database.SessionLocal() as session:
        row = session.get(models.IdentitySubmission, submission_id)
        assert identite.personne_verifiee(session, row.account_id)
        assert session.query(models.Notification).filter_by(event_key=f"identity_approved:{submission_id}").count() == 1
    status = client.get(f"{API}/me/identity", headers=bearer(tokens)).json()
    assert status["verified"] is True and status["can_submit"] is False
    again = upload(client, tokens, phone, "recto", jpeg())
    assert again.status_code == 409 and again.json()["detail"] == {"code": "identity_already_verified"}


def test_a_refusal_carries_its_reason_to_the_person(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone, submission_id = submitted(client, database)
    reviewer(database)
    connect(client, browser, env, admin, qr)

    assert decide(browser, submission_id, {"action": "reject"}).json()["detail"] == {"code": "reason_required"}
    refused = decide(browser, submission_id, {"action": "reject", "reason_code": "unreadable", "reason_text": "La photo du recto est floue."})
    assert refused.json()["submission"]["status"] == "rejected"

    status = client.get(f"{API}/me/identity", headers=bearer(tokens)).json()
    assert status["submission"]["reason_code"] == "unreadable"
    assert status["submission"]["message"] == "La photo du recto est floue."
    assert status["verified"] is False and status["can_submit"] is True
    assert submit(client, tokens, phone, dossier(files(client, tokens, phone))).status_code == 200


def test_a_reviewer_never_decides_their_own_dossier(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone = admin
    with database.SessionLocal() as session:
        profils_de_test.client(session, ADMIN_TELEGRAM_ID, first_name="Admin")
    response = submit(client, tokens, phone, dossier(files(client, tokens, phone)))
    submission_id = response.json()["submission"]["id"]
    reviewer(database)
    connect(client, browser, env, admin, qr)

    own = decide(browser, submission_id, {"action": "approve", "checks": CHECKS})

    assert own.status_code == 403 and own.json()["detail"] == {"code": "reviewer_is_subject"}


def test_withdrawing_an_identity_suspends_the_provider_too(client, browser, env, admin, qr):
    database, _ = env
    tokens, phone, submission_id = submitted(client, database)
    with database.SessionLocal() as session:
        account_id = profils_de_test.provider(session, PERSON_TELEGRAM_ID, "Grâce Mbala", verified=False).account_id
        # Sa photo de profil est déjà comparée : il n'attendait que son identité.
        profils_de_test.photo_acceptee(session, account_id)
        session.commit()
    reviewer(database)
    connect(client, browser, env, admin, qr)
    decide(browser, submission_id, {"action": "approve", "checks": CHECKS})
    with database.SessionLocal() as session:
        # L'équipe est prévenue qu'elle peut l'activer.
        assert session.query(models.Notification).filter_by(
            event_key=f"admin_provider_identity_ready:identity:{submission_id}"
        ).count() >= 1
    activated = browser.post(
        f"{CONSOLE}/providers/{account_id}/decision", json={"action": "verify", "checks": {"profile_reviewed": True}}, headers=WRITE
    )
    assert activated.json()["provider"]["verified"] is True

    revoked = decide(browser, submission_id, {"action": "revoke", "reason_code": "other", "reason_text": "Pièce signalée volée."})

    assert revoked.json()["submission"]["status"] == "revoked"
    with database.SessionLocal() as session:
        row = session.get(models.IdentitySubmission, submission_id)
        assert not identite.personne_verifiee(session, row.account_id)
        assert profils_de_test.profils.provider_profile(session, row.account_id).is_suspended
    lifted = browser.post(f"{CONSOLE}/providers/{account_id}/decision", json={"action": "unsuspend"}, headers=WRITE)
    assert lifted.status_code == 409 and lifted.json()["detail"]["code"] == "identity_not_verified"


def test_a_legal_hold_needs_a_reason_and_is_logged(client, browser, env, admin, qr):
    database, _ = env
    _, _, submission_id = submitted(client, database)
    reviewer(database)
    connect(client, browser, env, admin, qr)
    path = f"{CONSOLE}/identity-submissions/{submission_id}/legal-hold"

    assert browser.post(path, json={"hold": True, "reason": ""}, headers=WRITE).status_code == 422
    held = browser.post(path, json={"hold": True, "reason": "Enquête de police n° 42"}, headers=WRITE).json()["submission"]
    assert held["legal_hold"]["reason"] == "Enquête de police n° 42"
    assert browser.post(path, json={"hold": True, "reason": "encore"}, headers=WRITE).status_code == 200
    cleared = browser.post(path, json={"hold": False, "reason": "Enquête close"}, headers=WRITE).json()["submission"]
    assert cleared["legal_hold"] is None
    assert [event["action"] for event in cleared["events"]] == ["submitted", "hold_set", "hold_cleared"]


# --- Effacement ---------------------------------------------------------------------------


def _decided(database, submission_id, status, days_ago, **extra):
    with database.SessionLocal() as session:
        row = session.get(models.IdentitySubmission, submission_id)
        admin_id = session.query(models.AdminRole).one().account_id
        row.status = status
        row.decided_by_account_id = admin_id
        row.decided_at = datetime.utcnow() - timedelta(days=days_ago)
        row.reason_code = None if status == "approved" else "unreadable"
        for name, value in extra.items():
            setattr(row, name, value)
        session.commit()
        return row.account_id


def _state(database, submission_id):
    with database.SessionLocal() as session:
        row = session.get(models.IdentitySubmission, submission_id)
        out = {}
        for usage in identite.USAGES:
            stored = identite.file_of(session, row, usage)
            out[usage] = stored.deleted_at is not None and stored.sha256 is None
            assert stored.deleted_at is None or not fichiers._path(stored.id, fichiers.IDENTITE).exists()
        return out


def _purge(database, now=None):
    with database.SessionLocal() as session:
        return identite.purge(session, now=now)


def test_files_never_put_in_a_dossier_are_erased_after_a_day(client, env, alerts):
    database, _ = env
    tokens, phone = person(client, database)
    ids = files(client, tokens, phone)

    assert _purge(database) == 0
    assert _purge(database, now=datetime.utcnow() + timedelta(hours=25)) == 3
    with database.SessionLocal() as session:
        for file_id in ids.values():
            stored = session.get(models.StoredFile, file_id)
            assert stored.deleted_at is not None and stored.sha256 is None
            assert not fichiers._path(file_id, fichiers.IDENTITE).exists()
    assert _purge(database, now=datetime.utcnow() + timedelta(hours=25)) == 0  # relancée : rien


def test_a_refused_dossier_is_erased_after_30_days_unless_held(client, env, admin):
    database, _ = env
    _, _, submission_id = submitted(client, database)
    _decided(database, submission_id, "rejected", days_ago=29)
    assert _purge(database) == 0

    _decided(database, submission_id, "rejected", days_ago=31, legal_hold_reason="Fraude signalée",
             legal_hold_at=datetime.utcnow(), legal_hold_by_account_id=1)
    assert _purge(database) == 0, "un blocage légal suspend l'effacement"

    _decided(database, submission_id, "rejected", days_ago=31, legal_hold_reason=None, legal_hold_at=None,
             legal_hold_by_account_id=None)
    assert _purge(database) == 3
    assert _state(database, submission_id) == {"recto": True, "verso": True, "video": True}
    with database.SessionLocal() as session:
        assert [event.action for event in identite.events(session, submission_id)].count("purged") == 3


def test_an_accepted_identity_keeps_its_document_but_loses_its_video_after_30_days(client, env, admin):
    database, _ = env
    _, _, submission_id = submitted(client, database)
    account_id = _decided(database, submission_id, "approved", days_ago=31)

    assert _purge(database) == 1
    assert _state(database, submission_id) == {"recto": False, "verso": False, "video": True}
    with database.SessionLocal() as session:
        assert identite.personne_verifiee(session, account_id), "il reste « vérifié par X le JJ/MM »"


def test_a_purge_is_a_scheduled_daily_task():
    from backend.app import taches

    assert taches.CALENDRIER["purge-identite"].frequence.cron == "30 2 * * *"
