"""Vérification d'identité d'une personne : pièce d'identité et vidéo du
visage, revues par l'équipe NexisHub (décisions de Ben du 25/12/2026,
docs/CONCEPTION_IDENTITE_PRESTATAIRE.md).

Une personne, et non un profil : un simple client peut être vérifié (pour
devenir représentant ou intervenant d'une entreprise), un prestataire l'est
de la même façon. Une personne déjà vérifiée ne l'est jamais une seconde fois
(décision du 27/11/2026). **Seule source de la règle « personne vérifiée » :
`personne_verifiee`.**

Règles :

- **dans l'app seulement**, depuis un téléphone vérifié par Apple ou Google
  (sinon refus, `device_not_attested`) : caméra seule, jamais la galerie ;
- envoi en deux temps : chaque fichier (`store_file`), puis le dossier
  (`submit`), avec une clé d'idempotence côté route ;
- un dossier nouveau remplace celui encore en attente (`superseded`) ;
- **décision humaine seulement**, par un vérificateur d'identité (rôle
  dédié, `identity_reviewers`, qui ne vaut que pour un admin actif), jamais
  sur son propre dossier ; accepter exige les quatre contrôles cochés ;
- chaque ouverture d'un fichier est inscrite avant qu'il ne parte
  (`identity_file_reads`) ;
- effacement réel aux durées de `CONSERVATION`, sauf blocage légal
  (`purge`, tâche quotidienne `purge-identite`).

Aucune image ni vidéo ne part vers un service d'IA (AGENTS.md).

Rôle de vérificateur, sans route d'API, toujours avec une raison :

    python -m backend.app.identite verificateur ajouter <identifiant Telegram> --raison "..."
    python -m backend.app.identite verificateur retirer <identifiant Telegram> --raison "..."
    python -m backend.app.identite verificateur liste
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import admins, attestation, fichiers, identite_formats, ledger, profils
from backend.app.models import (
    IDENTITY_DOCUMENT_TYPES,
    IDENTITY_FILE_PURPOSES,
    IDENTITY_HEAD_TURNS,
    IDENTITY_REJECTION_REASONS,
    Device,
    IdentityFileRead,
    IdentityReviewer,
    IdentitySubmission,
    IdentitySubmissionEvent,
    StoredFile,
)

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 3 * 1024 * 1024
MAX_VIDEO_BYTES = 12 * 1024 * 1024
# Fichiers envoyés et pas encore dans un dossier, par personne et par 24 h :
# trois dossiers complets (recto, verso, vidéo) et quelques reprises.
MAX_UNATTACHED_PER_DAY = 12
MAX_SUBMISSIONS_PER_DAY = 3
DAY = timedelta(days=1)
MAX_REASON_TEXT = 300
MAX_REASON = 500
# Contrôles faits par le vérificateur, tous cochés pour accepter.
APPROVAL_CHECKS = ("name_matches", "face_matches", "document_valid", "head_turns_done")
# Usages lisibles d'un dossier, par leur nom dans les routes.
USAGES = {"recto": "recto_file_id", "verso": "verso_file_id", "video": "video_file_id"}
READ_CHANNELS = ("console",)


@dataclass(frozen=True)
class Conservation:
    """Durées de conservation des fichiers d'identité, en un seul endroit.

    **À confirmer par l'avocat avant le lancement** (décision de Ben du
    25/12/2026 : coder avec les durées proposées). Les changer ici suffit :
    la tâche `purge-identite` les relit à chaque passage."""

    jamais_rattache: timedelta = timedelta(hours=24)
    refuse_ou_remplace: timedelta = timedelta(days=30)
    video_apres_accord: timedelta = timedelta(days=30)


CONSERVATION = Conservation()
# Statuts dont tous les fichiers s'effacent après `refuse_ou_remplace`.
CLOSED_STATUSES = ("rejected", "superseded", "revoked")


class IdentityRefused(ValueError):
    def __init__(self, code: str, http_status: int = 409):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --- La règle --------------------------------------------------------------------


def personne_verifiee(db: Session, account_id: int | None) -> bool:
    """La personne de ce compte a une identité acceptée par l'équipe."""
    if account_id is None:
        return False
    return db.scalar(
        select(exists().where(IdentitySubmission.account_id == account_id, IdentitySubmission.status == "approved"))
    )


# --- Fichiers ----------------------------------------------------------------------


def require_attested_device(db: Session, device_id: int, now: datetime) -> Device:
    device = db.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise IdentityRefused("unauthorized", 401)
    if not attestation.is_attested(device, now):
        raise IdentityRefused("device_not_attested", 403)
    return device


def store_file(db: Session, account_id: int, purpose: str, data: bytes, *, now: datetime | None = None) -> StoredFile:
    """Contrôle, nettoie, chiffre et écrit un fichier de dossier. L'appelant
    valide : sans validation, le fichier écrit n'est jamais servi et la tâche
    d'effacement ne le voit pas (pas de ligne)."""
    now = now or _utcnow()
    if purpose not in IDENTITY_FILE_PURPOSES:
        raise IdentityRefused("invalid_purpose", 422)
    if personne_verifiee(db, account_id):
        raise IdentityRefused("identity_already_verified")
    if not data:
        raise IdentityRefused("empty_file", 400)
    video = purpose == "identity_video"
    if len(data) > (MAX_VIDEO_BYTES if video else MAX_IMAGE_BYTES):
        raise IdentityRefused("file_too_large", 413)
    recent = db.scalar(
        select(func.count())
        .select_from(StoredFile)
        .where(
            StoredFile.owner_account_id == account_id,
            StoredFile.purpose.in_(IDENTITY_FILE_PURPOSES),
            StoredFile.created_at >= now - DAY,
        )
    ) or 0
    if recent >= MAX_UNATTACHED_PER_DAY:
        raise IdentityRefused("too_many_files", 429)
    try:
        if video:
            checked = identite_formats.inspect_mp4(data)
            return fichiers.write_new(db, account_id, purpose, "video/mp4", checked.data, duration_ms=checked.duration_ms)
        cleaned = identite_formats.clean_jpeg(data)
    except identite_formats.FormatRefused as refusal:
        raise IdentityRefused(refusal.code, 415 if refusal.code == "unsupported_file_type" else 422) from refusal
    return fichiers.write_new(db, account_id, purpose, "image/jpeg", cleaned)


# --- Dossier ------------------------------------------------------------------------


def _event(db: Session, submission: IdentitySubmission, action: str, actor: int | None, detail: str | None, now: datetime) -> None:
    db.add(
        IdentitySubmissionEvent(
            submission_id=submission.id, action=action, actor_account_id=actor, detail=detail, created_at=now
        )
    )


def profile_name(db: Session, account_id: int) -> str | None:
    """Nom à comparer avec la pièce : celui du profil prestataire, sinon du
    profil client."""
    provider = profils.provider_profile(db, account_id)
    if provider is not None and provider.full_name:
        return provider.full_name
    client = profils.client_profile(db, account_id)
    if client is None:
        return None
    name = " ".join(part for part in (client.first_name, getattr(client, "last_name", None)) if part)
    return name or None


def _own_unattached(db: Session, account_id: int, file_id, purpose: str, now: datetime) -> StoredFile:
    if not isinstance(file_id, str) or len(file_id) != 32:
        raise IdentityRefused("invalid_files", 422)
    row = db.get(StoredFile, file_id, with_for_update=True)
    attached = db.scalar(
        select(
            exists().where(
                or_(
                    IdentitySubmission.recto_file_id == file_id,
                    IdentitySubmission.verso_file_id == file_id,
                    IdentitySubmission.video_file_id == file_id,
                )
            )
        )
    )
    if (
        row is None
        or row.owner_account_id != account_id
        or row.purpose != purpose
        or row.deleted_at is not None
        or attached
        or row.created_at < now - CONSERVATION.jamais_rattache
    ):
        raise IdentityRefused("invalid_files", 422)
    return row


def submit(
    db: Session,
    *,
    account_id: int,
    device_id: int,
    app_version: str,
    document_type: str,
    recto_file_id: str,
    verso_file_id: str | None,
    video_file_id: str,
    head_turns: list,
    now: datetime | None = None,
) -> IdentitySubmission:
    """Dépose le dossier (sans valider). Remplace celui encore en attente."""
    now = now or _utcnow()
    device = require_attested_device(db, device_id, now)
    if device.account_id != account_id:
        raise IdentityRefused("unauthorized", 401)
    if document_type not in IDENTITY_DOCUMENT_TYPES:
        raise IdentityRefused("invalid_document_type", 422)
    if not isinstance(head_turns, list) or ",".join(str(turn) for turn in head_turns) not in IDENTITY_HEAD_TURNS:
        raise IdentityRefused("invalid_head_turns", 422)
    if (document_type == "passport") != (verso_file_id is None):
        raise IdentityRefused("verso_not_allowed" if document_type == "passport" else "verso_required", 422)
    if profile_name(db, account_id) is None:
        raise IdentityRefused("profile_required")
    if personne_verifiee(db, account_id):
        raise IdentityRefused("identity_already_verified")
    recent = db.scalar(
        select(func.count())
        .select_from(IdentitySubmission)
        .where(IdentitySubmission.account_id == account_id, IdentitySubmission.created_at >= now - DAY)
    ) or 0
    if recent >= MAX_SUBMISSIONS_PER_DAY:
        raise IdentityRefused("too_many_submissions", 429)
    ids = [recto_file_id, video_file_id] + ([verso_file_id] if verso_file_id is not None else [])
    if len(set(ids)) != len(ids):
        raise IdentityRefused("invalid_files", 422)
    # Toujours dans le même ordre : deux envois croisés ne s'attendent pas.
    wanted = {recto_file_id: "identity_recto", video_file_id: "identity_video"}
    if verso_file_id is not None:
        wanted[verso_file_id] = "identity_verso"
    files = {file_id: _own_unattached(db, account_id, file_id, wanted[file_id], now) for file_id in sorted(wanted)}
    video = files[video_file_id]

    pending = db.scalars(
        select(IdentitySubmission)
        .where(IdentitySubmission.account_id == account_id, IdentitySubmission.status == "submitted")
        .with_for_update()
    ).one_or_none()
    if pending is not None:
        pending.status = "superseded"
        pending.superseded_at = now
        _event(db, pending, "superseded", None, None, now)
        db.flush()
    submission = IdentitySubmission(
        account_id=account_id,
        document_type=document_type,
        recto_file_id=recto_file_id,
        verso_file_id=verso_file_id,
        video_file_id=video_file_id,
        head_turns=",".join(head_turns),
        video_duration_ms=video.duration_ms,
        device_id=device.id,
        platform=device.platform,
        app_version=app_version,
        attestation_source=device.attestation_source,
        status="submitted",
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(submission)
            db.flush()
    except IntegrityError as error:
        # Un autre dossier vient d'être déposé au même instant.
        raise IdentityRefused("submission_conflict") from error
    _event(db, submission, "submitted", account_id, None, now)
    from backend.app import evenements

    evenements.identity_submitted(db, submission)
    db.flush()
    return submission


def latest_submission(db: Session, account_id: int) -> IdentitySubmission | None:
    return db.scalars(
        select(IdentitySubmission)
        .where(IdentitySubmission.account_id == account_id)
        .order_by(IdentitySubmission.created_at.desc(), IdentitySubmission.id.desc())
        .limit(1)
    ).first()


def status_for_person(db: Session, account_id: int) -> dict:
    """Ce que voit la personne : l'état de son dernier dossier, jamais ses
    fichiers (elle les avait sur son téléphone) ni le nom du vérificateur."""
    latest = latest_submission(db, account_id)
    verified = personne_verifiee(db, account_id)
    view = None
    if latest is not None:
        view = {
            "id": latest.id,
            "status": latest.status,
            "document_type": latest.document_type,
            "submitted_at": _iso(latest.created_at),
            "decided_at": _iso(latest.decided_at),
            "reason_code": latest.reason_code if latest.status == "rejected" else None,
            "message": latest.reason_text if latest.status == "rejected" else None,
        }
    return {
        "verified": verified,
        "submission": view,
        "can_submit": not verified and profile_name(db, account_id) is not None,
    }


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


# --- Vérificateurs -------------------------------------------------------------------


def is_reviewer(db: Session, account_id: int | None) -> bool:
    if account_id is None or not admins.is_admin_account(db, account_id):
        return False
    return db.scalar(
        select(exists().where(IdentityReviewer.account_id == account_id, IdentityReviewer.revoked_at.is_(None)))
    )


def require_reviewer(db: Session, account_id: int) -> None:
    if not is_reviewer(db, account_id):
        raise IdentityRefused("identity_reviewer_required", 403)


def _locked_submission(db: Session, submission_id: int) -> IdentitySubmission:
    submission = db.get(IdentitySubmission, submission_id, with_for_update=True)
    if submission is None:
        raise IdentityRefused("identity_submission_not_found", 404)
    return submission


def submissions(db: Session, status: str | None, limit: int) -> list[IdentitySubmission]:
    query = select(IdentitySubmission)
    if status is not None:
        query = query.where(IdentitySubmission.status == status)
    # En attente : le plus ancien d'abord ; sinon, le plus récent.
    order = (
        (IdentitySubmission.created_at, IdentitySubmission.id)
        if status == "submitted"
        else (IdentitySubmission.created_at.desc(), IdentitySubmission.id.desc())
    )
    return list(db.scalars(query.order_by(*order).limit(max(1, min(limit, 50)))))


def pending_count(db: Session) -> int:
    return db.scalar(
        select(func.count()).select_from(IdentitySubmission).where(IdentitySubmission.status == "submitted")
    ) or 0


def file_of(db: Session, submission: IdentitySubmission, usage: str) -> StoredFile | None:
    if usage not in USAGES:
        raise IdentityRefused("invalid_usage", 404)
    file_id = getattr(submission, USAGES[usage])
    return db.get(StoredFile, file_id) if file_id is not None else None


def read_file(
    db: Session, *, submission_id: int, usage: str, reader_account_id: int, channel: str, now: datetime | None = None
) -> tuple[StoredFile, bytes]:
    """Un fichier du dossier pour un vérificateur. L'ouverture est inscrite
    et validée avant que le contenu ne soit lu : pas de lecture sans trace."""
    now = now or _utcnow()
    if channel not in READ_CHANNELS:
        raise ValueError(channel)
    require_reviewer(db, reader_account_id)
    submission = db.get(IdentitySubmission, submission_id)
    if submission is None:
        raise IdentityRefused("identity_submission_not_found", 404)
    stored = file_of(db, submission, usage)
    if stored is None:
        raise IdentityRefused("file_not_found", 404)
    if stored.deleted_at is not None:
        raise IdentityRefused("file_deleted", 410)
    db.add(
        IdentityFileRead(
            submission_id=submission.id, file_id=stored.id, reader_account_id=reader_account_id, channel=channel, read_at=now
        )
    )
    db.commit()
    try:
        return stored, fichiers.read(stored)
    except fichiers.FileRefused as refusal:
        raise IdentityRefused(refusal.code, refusal.http_status) from refusal


def _reason_text(value) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise IdentityRefused("invalid_request", 422)
    value = value.strip()
    if len(value) > MAX_REASON_TEXT:
        raise IdentityRefused("reason_text_too_long", 422)
    return value or None


def decide(
    db: Session,
    *,
    submission_id: int,
    reviewer_account_id: int,
    action: str,
    checks: dict | None = None,
    reason_code: str | None = None,
    reason_text: str | None = None,
    now: datetime | None = None,
) -> IdentitySubmission:
    """Accepter (`approve`), refuser (`reject`) un dossier en attente, ou
    retirer (`revoke`) une identité acceptée (fraude découverte). Valide.

    Rejouer la même décision rend le dossier tel quel. Un retrait suspend
    aussi le profil prestataire de la personne, dans la même transaction."""
    now = now or _utcnow()
    if action not in ("approve", "reject", "revoke"):
        raise IdentityRefused("invalid_request", 422)
    require_reviewer(db, reviewer_account_id)
    submission = _locked_submission(db, submission_id)
    if submission.account_id == reviewer_account_id:
        raise IdentityRefused("reviewer_is_subject", 403)
    final = {"approve": "approved", "reject": "rejected", "revoke": "revoked"}[action]
    if submission.status == final:
        db.rollback()
        return submission
    expected = "approved" if action == "revoke" else "submitted"
    if submission.status != expected:
        raise IdentityRefused("identity_submission_not_pending" if action != "revoke" else "identity_not_approved")
    text = _reason_text(reason_text)
    if action == "approve":
        if not all((checks or {}).get(name) is True for name in APPROVAL_CHECKS):
            raise IdentityRefused("checks_required", 422)
        if reason_code is not None:
            raise IdentityRefused("invalid_request", 422)
        stored_reason, text = None, None
    else:
        if reason_code not in IDENTITY_REJECTION_REASONS:
            raise IdentityRefused("reason_required", 422)
        stored_reason = reason_code
    submission.status = final
    submission.decided_by_account_id = reviewer_account_id
    submission.decided_at = now
    submission.reason_code = stored_reason
    submission.reason_text = text
    _event(db, submission, final, reviewer_account_id, stored_reason, now)
    db.flush()
    from backend.app import evenements

    evenements.identity_decided(db, submission)
    if action == "revoke":
        from backend.app import photos_profil

        photos_profil.identity_revoked(db, submission.account_id, now)
        provider = profils.provider_profile(db, submission.account_id)
        if provider is not None and not provider.is_suspended:
            profils.set_suspended(db, submission.account_id, True)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise IdentityRefused("identity_submission_not_pending") from error
    return submission


def set_legal_hold(
    db: Session, *, submission_id: int, reviewer_account_id: int, hold: bool, reason: str, now: datetime | None = None
) -> IdentitySubmission:
    """Pose ou lève le blocage légal d'un dossier (fraude signalée, enquête) :
    aucun de ses fichiers ne s'efface tant qu'il est posé. Raison obligatoire,
    inscrite au journal. Valide ; même état demandé : rien ne change."""
    now = now or _utcnow()
    reason = (reason or "").strip() if isinstance(reason, str) else ""
    if not reason or len(reason) > MAX_REASON:
        raise IdentityRefused("reason_required", 422)
    require_reviewer(db, reviewer_account_id)
    submission = _locked_submission(db, submission_id)
    if (submission.legal_hold_reason is not None) == hold:
        db.rollback()
        return submission
    if hold:
        submission.legal_hold_reason, submission.legal_hold_at = reason, now
        submission.legal_hold_by_account_id = reviewer_account_id
    else:
        submission.legal_hold_reason = submission.legal_hold_at = submission.legal_hold_by_account_id = None
    _event(db, submission, "hold_set" if hold else "hold_cleared", reviewer_account_id, reason, now)
    db.commit()
    return submission


def events(db: Session, submission_id: int) -> list[IdentitySubmissionEvent]:
    return list(
        db.scalars(
            select(IdentitySubmissionEvent)
            .where(IdentitySubmissionEvent.submission_id == submission_id)
            .order_by(IdentitySubmissionEvent.id)
        )
    )


def reads(db: Session, submission_id: int) -> list[IdentityFileRead]:
    return list(
        db.scalars(
            select(IdentityFileRead).where(IdentityFileRead.submission_id == submission_id).order_by(IdentityFileRead.id)
        )
    )


# --- Effacement ----------------------------------------------------------------------


def _due_files(db: Session, now: datetime) -> list[tuple[StoredFile, IdentitySubmission | None]]:
    """Fichiers d'identité dont la durée de conservation est passée."""
    due: list[tuple[StoredFile, IdentitySubmission | None]] = []
    attached = or_(
        IdentitySubmission.recto_file_id == StoredFile.id,
        IdentitySubmission.verso_file_id == StoredFile.id,
        IdentitySubmission.video_file_id == StoredFile.id,
    )
    for stored in db.scalars(
        select(StoredFile).where(
            StoredFile.purpose.in_(IDENTITY_FILE_PURPOSES),
            StoredFile.deleted_at.is_(None),
            StoredFile.created_at < now - CONSERVATION.jamais_rattache,
            ~exists().where(attached),
        )
    ):
        due.append((stored, None))
    closed_before = now - CONSERVATION.refuse_ou_remplace
    for submission in db.scalars(
        select(IdentitySubmission).where(
            IdentitySubmission.legal_hold_reason.is_(None),
            or_(
                (IdentitySubmission.status.in_(("rejected", "revoked")) & (IdentitySubmission.decided_at < closed_before)),
                ((IdentitySubmission.status == "superseded") & (IdentitySubmission.superseded_at < closed_before)),
                (
                    (IdentitySubmission.status == "approved")
                    & (IdentitySubmission.decided_at < now - CONSERVATION.video_apres_accord)
                ),
            ),
        )
    ):
        usages = ("video",) if submission.status == "approved" else tuple(USAGES)
        for usage in usages:
            stored = file_of(db, submission, usage)
            if stored is not None and stored.deleted_at is None:
                due.append((stored, submission))
    return due


def purge(db: Session, now: datetime | None = None) -> int:
    """Efface pour de bon les fichiers d'identité arrivés au bout de leur
    conservation (disque ou bucket, puis ligne marquée, empreinte vidée).
    Idempotente : relancée, elle ne refait rien. Valide après chaque fichier :
    une panne au milieu ne laisse jamais une ligne « effacée » dont le
    fichier existerait encore. Rend le nombre de fichiers effacés."""
    now = now or _utcnow()
    erased = 0
    for stored, submission in _due_files(db, now):
        row = db.get(StoredFile, stored.id, with_for_update=True)
        if row is None or row.deleted_at is not None:
            continue
        # Relu sous verrou : un blocage posé entre-temps l'emporte.
        if submission is not None:
            current = db.get(IdentitySubmission, submission.id, with_for_update=True)
            if current is None or current.legal_hold_reason is not None:
                db.rollback()
                continue
        fichiers.erase(row, now)
        if submission is not None:
            _event(db, submission, "purged", None, row.purpose, now)
        db.commit()
        erased += 1
    return erased


# --- Commande du rôle ---------------------------------------------------------------


def _active_reviewer(db: Session, account_id: int) -> IdentityReviewer | None:
    return db.scalars(
        select(IdentityReviewer).where(IdentityReviewer.account_id == account_id, IdentityReviewer.revoked_at.is_(None))
    ).one_or_none()


def grant_reviewer(db: Session, telegram_id, reason: str, now: datetime | None = None) -> IdentityReviewer:
    """Donne le rôle de vérificateur à un admin actif. Déjà donné : le rôle
    existant est rendu."""
    telegram_id, reason = admins._telegram_id(telegram_id), admins._reason(reason)
    account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id)
    if account_id is None or not admins.is_admin_account(db, account_id):
        raise admins.AdminError(f"{telegram_id} n'est pas admin : donner d'abord le rôle admin.")
    existing = _active_reviewer(db, account_id)
    if existing is not None:
        return existing
    role = IdentityReviewer(account_id=account_id, granted_at=now or _utcnow(), granted_reason=reason)
    db.add(role)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return _active_reviewer(db, account_id)
    return role


def revoke_reviewer(db: Session, telegram_id, reason: str, now: datetime | None = None) -> IdentityReviewer:
    telegram_id, reason = admins._telegram_id(telegram_id), admins._reason(reason)
    account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id)
    role = _active_reviewer(db, account_id) if account_id is not None else None
    if role is None:
        raise admins.AdminError(f"{telegram_id} n'est pas vérificateur d'identité.")
    role.revoked_at = now or _utcnow()
    role.revoked_reason = reason
    db.commit()
    return role


def main(argv: list[str] | None = None) -> int:
    from backend.app.database import SessionLocal

    parser = argparse.ArgumentParser(prog="python -m backend.app.identite")
    groupes = parser.add_subparsers(dest="groupe", required=True)
    verificateur = groupes.add_parser("verificateur", help="rôle de vérificateur d'identité")
    commandes = verificateur.add_subparsers(dest="commande", required=True)
    for nom, aide in (("ajouter", "donne le rôle"), ("retirer", "retire le rôle")):
        commande = commandes.add_parser(nom, help=aide)
        commande.add_argument("telegram_id")
        commande.add_argument("--raison", required=True)
    commandes.add_parser("liste", help="vérificateurs actifs")
    args = parser.parse_args(argv)
    with SessionLocal() as db:
        try:
            if args.commande == "ajouter":
                role = grant_reviewer(db, args.telegram_id, args.raison)
                print(f"Vérificateur : {args.telegram_id} (depuis le {role.granted_at:%d/%m/%Y %H:%M} UTC)")
            elif args.commande == "retirer":
                revoke_reviewer(db, args.telegram_id, args.raison)
                print(f"{args.telegram_id} n'est plus vérificateur d'identité.")
            else:
                rows = db.scalars(
                    select(IdentityReviewer).where(IdentityReviewer.revoked_at.is_(None)).order_by(IdentityReviewer.granted_at)
                ).all()
                for row in rows:
                    print(f"compte {row.account_id}\tdepuis le {row.granted_at:%d/%m/%Y %H:%M} UTC\t{row.granted_reason}")
                if not rows:
                    print("Aucun vérificateur d'identité.")
        except admins.AdminError as error:
            print(error, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
