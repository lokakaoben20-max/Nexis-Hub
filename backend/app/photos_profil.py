"""Photo de profil d'une personne, client ou prestataire. Seul endroit de ses
règles (décision de Ben du 27/12/2026 : à l'arrivée, le client voit la photo
du prestataire, comparée à sa pièce d'identité par un vérificateur).

- **Une photo par personne**, envoyée depuis l'app, gardée chiffrée dans le
  coffre des photos (backend/app/fichiers.py). JPEG seulement, nettoyé de
  ses métadonnées (dont la position GPS) par `identite_formats.clean_jpeg`.
- **Personne sans profil prestataire** : sa photo est `unchecked`, montrée
  tout de suite à elle-même. Personne d'autre ne la voit pour l'instant.
- **Prestataire** : chaque photo est `pending` jusqu'à la décision d'un
  vérificateur d'identité (rôle dédié), qui la compare à la pièce d'un
  dossier d'identité accepté. Les clients ne voient que la photo acceptée
  (`photo_verifiee`, `verified`) ; une nouvelle photo en attente ne remplace
  l'ancienne, pour eux, qu'une fois acceptée. Un prestataire ne retire pas
  sa photo : il la remplace. Il n'est activé qu'avec une photo acceptée
  (`profils.verify_provider`).
- Devenir prestataire met la photo `unchecked` en attente de revue.
- Une identité retirée met fin à la photo acceptée.
- **Effacement** : le fichier d'une photo arrivée à sa fin (remplacée,
  retirée, refusée) est effacé par `purge` (tâche quotidienne de l'effacement
  des identités) ; la ligne reste, sans fichier.

Aucune photo ne part vers un service d'IA (AGENTS.md).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import fichiers, identite_formats, profils
from backend.app.models import PROFILE_PHOTO_REJECTION_REASONS, ProfilePhoto, StoredFile

PURPOSE = "profile_photo"
MAX_BYTES = 3 * 1024 * 1024
MAX_PER_DAY = 10
DAY = timedelta(days=1)
NEW = ("unchecked", "pending")


class PhotoRefused(ValueError):
    def __init__(self, code: str, http_status: int = 409):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def _now() -> datetime:
    return datetime.utcnow()


def _identite():
    # Importé à l'appel : identite importe ce module (retrait d'une identité).
    from backend.app import identite

    return identite


def _events():
    from backend.app import evenements

    return evenements


def _is_provider(db: Session, account_id: int) -> bool:
    return profils.provider_profile(db, account_id) is not None


def _alive(db: Session, account_id: int, *, lock: bool = False) -> list[ProfilePhoto]:
    query = (
        select(ProfilePhoto)
        .where(ProfilePhoto.account_id == account_id, ProfilePhoto.ended_at.is_(None))
        .order_by(ProfilePhoto.id)
    )
    if lock:
        query = query.with_for_update()
    return list(db.scalars(query))


def _end(photo: ProfilePhoto, reason: str, now: datetime) -> None:
    photo.ended_at = now
    photo.end_reason = reason


# --- Lecture ------------------------------------------------------------------------


def own(db: Session, account_id: int) -> ProfilePhoto | None:
    """La photo que la personne voit d'elle-même : la plus récente encore
    vivante (en attente de revue s'il y en a une)."""
    alive = _alive(db, account_id)
    return alive[-1] if alive else None


def verified(db: Session, account_id: int | None) -> ProfilePhoto | None:
    """La photo acceptée par un vérificateur, celle que voient les clients."""
    if account_id is None:
        return None
    return db.scalars(
        select(ProfilePhoto).where(
            ProfilePhoto.account_id == account_id, ProfilePhoto.ended_at.is_(None), ProfilePhoto.status == "approved"
        )
    ).one_or_none()


def photo_verifiee(db: Session, account_id: int | None) -> bool:
    """La personne a-t-elle une photo de profil acceptée ? Seule source de
    cette règle."""
    return verified(db, account_id) is not None


def stored_file(db: Session, photo: ProfilePhoto) -> StoredFile:
    stored = db.get(StoredFile, photo.file_id)
    if stored is None:
        raise PhotoRefused("photo_not_found", 404)
    return stored


def content(db: Session, photo: ProfilePhoto) -> bytes:
    try:
        return fichiers.read(stored_file(db, photo))
    except fichiers.FileRefused as refusal:
        raise PhotoRefused(refusal.code, refusal.http_status) from refusal


def view(photo: ProfilePhoto | None) -> dict | None:
    """Ce que l'app sait de la photo (jamais le fichier lui-même)."""
    if photo is None:
        return None
    return {
        "id": photo.id,
        "status": photo.status,
        "created_at": photo.created_at.isoformat(),
        "decided_at": photo.decided_at.isoformat() if photo.decided_at else None,
    }


def owner_view(db: Session, account_id: int) -> dict | None:
    """État de la photo pour la personne : sa photo, et la dernière photo
    refusée si elle est plus récente (pour lui dire d'en reprendre une)."""
    current = own(db, account_id)
    last_rejected = db.scalars(
        select(ProfilePhoto)
        .where(ProfilePhoto.account_id == account_id, ProfilePhoto.status == "rejected")
        .order_by(ProfilePhoto.id.desc())
        .limit(1)
    ).one_or_none()
    shown = view(current)
    if shown is None and last_rejected is None:
        return None
    rejected = last_rejected if last_rejected is not None and (current is None or last_rejected.id > current.id) else None
    return {
        "photo": shown,
        "rejected": None if rejected is None else {"reason_code": rejected.reason_code, "decided_at": rejected.decided_at.isoformat()},
    }


def pending(db: Session, limit: int = 20) -> list[ProfilePhoto]:
    """Photos de prestataires à comparer à la pièce, la plus ancienne d'abord."""
    return list(
        db.scalars(
            select(ProfilePhoto)
            .where(ProfilePhoto.status == "pending", ProfilePhoto.ended_at.is_(None))
            .order_by(ProfilePhoto.created_at, ProfilePhoto.id)
            .limit(max(1, min(limit, 50)))
        )
    )


def pending_count(db: Session) -> int:
    return db.scalar(
        select(func.count())
        .select_from(ProfilePhoto)
        .where(ProfilePhoto.status == "pending", ProfilePhoto.ended_at.is_(None))
    ) or 0


def pending_of(db: Session, account_id: int) -> ProfilePhoto | None:
    return db.scalars(
        select(ProfilePhoto).where(
            ProfilePhoto.account_id == account_id, ProfilePhoto.ended_at.is_(None), ProfilePhoto.status == "pending"
        )
    ).one_or_none()


# --- La personne --------------------------------------------------------------------


def upload(db: Session, account_id: int, data: bytes, *, now: datetime | None = None) -> ProfilePhoto:
    """Nouvelle photo de la personne. Remplace sa photo pas encore acceptée ;
    pour un prestataire, la photo acceptée reste celle des clients jusqu'à la
    décision sur la nouvelle. L'appelant valide (`commit`)."""
    now = now or _now()
    if not data:
        raise PhotoRefused("empty_file", 400)
    if len(data) > MAX_BYTES:
        raise PhotoRefused("file_too_large", 413)
    recent = db.scalar(
        select(func.count())
        .select_from(StoredFile)
        .where(StoredFile.owner_account_id == account_id, StoredFile.purpose == PURPOSE, StoredFile.created_at >= now - DAY)
    ) or 0
    if recent >= MAX_PER_DAY:
        raise PhotoRefused("too_many_files", 429)
    try:
        cleaned = identite_formats.clean_jpeg(data)
    except identite_formats.FormatRefused as refusal:
        raise PhotoRefused(refusal.code, 415 if refusal.code == "unsupported_file_type" else 422) from refusal
    provider = _is_provider(db, account_id)
    for photo in _alive(db, account_id, lock=True):
        if photo.status in NEW or not provider:
            _end(photo, "replaced", now)
    db.flush()
    stored = fichiers.write_new(db, account_id, PURPOSE, "image/jpeg", cleaned)
    photo = ProfilePhoto(account_id=account_id, file_id=stored.id, status="pending" if provider else "unchecked", created_at=now)
    try:
        with db.begin_nested():
            db.add(photo)
            db.flush()
    except IntegrityError as error:
        # Une autre photo vient d'être envoyée au même instant.
        raise PhotoRefused("photo_conflict") from error
    if photo.status == "pending":
        _events().profile_photo_submitted(db, photo)
    return photo


def remove(db: Session, account_id: int, *, now: datetime | None = None) -> None:
    """La personne retire sa photo. Un prestataire la remplace seulement : sa
    photo acceptée est celle que voient ses clients à l'arrivée. Retirer
    sans photo ne change rien. L'appelant valide."""
    now = now or _now()
    if _is_provider(db, account_id):
        raise PhotoRefused("provider_photo_required")
    for photo in _alive(db, account_id, lock=True):
        _end(photo, "removed", now)
    db.flush()


def provider_registered(db: Session, account_id: int) -> None:
    """La personne devient prestataire : sa photo passe en revue."""
    for photo in _alive(db, account_id, lock=True):
        if photo.status == "unchecked":
            photo.status = "pending"
            db.flush()
            _events().profile_photo_submitted(db, photo)


def identity_revoked(db: Session, account_id: int, now: datetime) -> None:
    """Identité retirée (fraude découverte) : la photo acceptée, comparée à
    cette pièce, ne vaut plus rien."""
    for photo in _alive(db, account_id, lock=True):
        if photo.status == "approved":
            _end(photo, "identity_revoked", now)
    db.flush()


# --- Le vérificateur ----------------------------------------------------------------


def decide(
    db: Session,
    *,
    photo_id: int,
    reviewer_account_id: int,
    action: str,
    reason_code: str | None = None,
    now: datetime | None = None,
) -> ProfilePhoto:
    """Accepter (`approve`) ou refuser (`reject`) une photo de prestataire,
    comparée à la pièce de son dossier d'identité accepté. Rejouer la même
    décision rend la photo telle quelle. L'appelant valide."""
    now = now or _now()
    if action not in ("approve", "reject"):
        raise PhotoRefused("invalid_request", 422)
    identite = _identite()
    if not identite.is_reviewer(db, reviewer_account_id):
        raise PhotoRefused("identity_reviewer_required", 403)
    photo = db.get(ProfilePhoto, photo_id, with_for_update=True)
    if photo is None:
        raise PhotoRefused("photo_not_found", 404)
    if photo.account_id == reviewer_account_id:
        raise PhotoRefused("reviewer_is_subject", 403)
    final = {"approve": "approved", "reject": "rejected"}[action]
    if photo.status == final:
        return photo
    if photo.status != "pending" or photo.ended_at is not None:
        raise PhotoRefused("photo_not_pending")
    if action == "approve":
        if reason_code is not None:
            raise PhotoRefused("invalid_request", 422)
        if not identite.personne_verifiee(db, photo.account_id):
            # Rien à quoi la comparer : l'identité d'abord.
            raise PhotoRefused("identity_not_verified")
        previous = verified(db, photo.account_id)
        if previous is not None:
            _end(previous, "replaced", now)
            db.flush()
    else:
        if reason_code not in PROFILE_PHOTO_REJECTION_REASONS:
            raise PhotoRefused("reason_required", 422)
        photo.reason_code = reason_code
        _end(photo, "rejected", now)
    photo.status = final
    photo.decided_by_account_id = reviewer_account_id
    photo.decided_at = now
    db.flush()
    _events().profile_photo_decided(db, photo)
    return photo


# --- Effacement ---------------------------------------------------------------------


def purge(db: Session, now: datetime | None = None) -> int:
    """Efface pour de bon le fichier des photos arrivées à leur fin.
    Idempotente ; valide après chaque fichier. Rend le nombre effacé."""
    now = now or _now()
    erased = 0
    due = list(
        db.scalars(
            select(StoredFile.id)
            .join(ProfilePhoto, ProfilePhoto.file_id == StoredFile.id)
            .where(ProfilePhoto.ended_at.is_not(None), StoredFile.deleted_at.is_(None))
        )
    )
    for file_id in due:
        row = db.get(StoredFile, file_id, with_for_update=True)
        if row is None or row.deleted_at is not None:
            db.rollback()
            continue
        fichiers.erase(row, now)
        db.commit()
        erased += 1
    return erased
