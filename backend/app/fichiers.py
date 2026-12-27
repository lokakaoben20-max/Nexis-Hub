"""Fichiers envoyés par les personnes (photos de réalisations) : gardés par le
backend lui-même, chiffrés, pour tous les canaux.

Jusqu'ici, toute photo passait par Telegram (un identifiant de fichier
Telegram, l'image restant chez Telegram). La Mini App et l'app mobile n'ont
pas ce mécanisme : le backend devient la seule mémoire des fichiers, quel que
soit le canal (décision de Ben, 2026-11-15 : les photos d'un nouveau service
s'envoient depuis la Mini App).

Règles :

- **type réel** : seul le contenu décide (JPEG, PNG ou WebP reconnus à leurs
  premiers octets), jamais le nom ni l'en-tête annoncé ;
- **taille** : au plus `MAX_PHOTO_BYTES` ;
- **chiffrement** : AES-256-GCM, une clé (`FILES_ENCRYPTION_KEY`), un nonce
  aléatoire par fichier, l'identifiant du fichier lié au chiffré (données
  associées) : un fichier copié sous un autre nom ne se déchiffre pas ;
- **écriture atomique** : fichier temporaire puis renommage ; la ligne en base
  n'est validée par l'appelant qu'après l'écriture réussie. Un fichier sur
  disque sans ligne (transaction annulée) n'est jamais servi ;
- **lecture** : seuls les admins (routes /api/admin/files) ; la personne qui
  a envoyé la photo ne la relit pas par l'API (elle l'a sur son téléphone).

Emplacement : `FILES_DIR`. En développement, défaut `var/fichiers` à la racine
du dépôt, et une clé créée une fois dans ce dossier (`.cle`). Hors
développement, `FILES_DIR` et `FILES_ENCRYPTION_KEY` sont obligatoires
(nexis_config) ; hébergé, `FILES_DIR` est un bucket monté dans le conteneur.

Pièces d'identité et vidéos du visage (backend/app/identite.py) : même
mécanisme, mais **coffre à part** (décision de Ben du 25/12/2026) : leur propre
clé `IDENTITY_FILES_ENCRYPTION_KEY` et leur propre emplacement
`IDENTITY_FILES_DIR`. Une fuite de la clé des photos de service n'ouvre pas les
pièces ; leurs sauvegardes peuvent avoir leur propre durée de vie.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import os
import secrets
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import IDENTITY_FILE_PURPOSES, ORGANIZATION_DOCUMENT_PURPOSE, STORED_FILE_PURPOSES, StoredFile

MAX_PHOTO_BYTES = 5 * 1024 * 1024
# Photos envoyées mais pas encore jointes à une demande : au plus autant par
# personne sur 24 h (une demande en prend au plus MAX_PHOTOS_PER_ADDITION).
MAX_UNATTACHED_PER_DAY = 30
MAX_PHOTOS_PER_ADDITION = 10
NONCE_BYTES = 12
KEY_BYTES = 32

_SIGNATURES = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)


class FileRefused(ValueError):
    def __init__(self, code: str, http_status: int = 400):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


class StorageNotConfigured(RuntimeError):
    pass


def sniff_image(data: bytes) -> str | None:
    """Type réel d'une image d'après ses premiers octets, sinon None."""
    for signature, content_type in _SIGNATURES:
        if data.startswith(signature):
            return content_type
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _development() -> bool:
    import nexis_config

    return nexis_config.environnement() == "developpement"


@dataclass(frozen=True)
class Coffre:
    """Un emplacement et sa clé de chiffrement."""

    dir_env: str
    key_env: str
    dev_dir: str


PHOTOS = Coffre("FILES_DIR", "FILES_ENCRYPTION_KEY", "fichiers")
IDENTITE = Coffre("IDENTITY_FILES_DIR", "IDENTITY_FILES_ENCRYPTION_KEY", "identite")


def coffre_of(purpose: str) -> Coffre:
    return IDENTITE if purpose in IDENTITY_FILE_PURPOSES else PHOTOS


def storage_dir(coffre: Coffre = PHOTOS) -> Path:
    configured = os.getenv(coffre.dir_env, "").strip()
    if configured:
        return Path(configured)
    if not _development():
        raise StorageNotConfigured(f"{coffre.dir_env} manquant")
    return _repo_root() / "var" / coffre.dev_dir


def _key(coffre: Coffre = PHOTOS) -> bytes:
    configured = os.getenv(coffre.key_env, "").strip()
    if configured:
        try:
            key = base64.urlsafe_b64decode(configured)
        except (binascii.Error, ValueError) as exc:
            raise StorageNotConfigured(f"{coffre.key_env} illisible (base64 de 32 octets attendu)") from exc
        if len(key) != KEY_BYTES:
            raise StorageNotConfigured(f"{coffre.key_env} doit faire 32 octets")
        if coffre is IDENTITE and configured == os.getenv(PHOTOS.key_env, "").strip():
            raise StorageNotConfigured(f"{coffre.key_env} doit être différente de {PHOTOS.key_env}")
        return key
    if not _development():
        raise StorageNotConfigured(f"{coffre.key_env} manquant")
    # Développement : une clé créée une fois, gardée à côté des fichiers.
    directory = storage_dir(coffre)
    directory.mkdir(parents=True, exist_ok=True)
    key_file = directory / ".cle"
    if not key_file.exists():
        try:
            with open(key_file, "xb") as handle:
                handle.write(secrets.token_bytes(KEY_BYTES))
        except FileExistsError:
            pass
    key = key_file.read_bytes()
    if len(key) != KEY_BYTES:
        raise StorageNotConfigured(f"{key_file} abîmée")
    return key


def new_key() -> str:
    """Clé à mettre dans FILES_ENCRYPTION_KEY ou IDENTITY_FILES_ENCRYPTION_KEY
    (une clé différente pour chacune) : python -m backend.app.fichiers"""
    return base64.urlsafe_b64encode(secrets.token_bytes(KEY_BYTES)).decode()


def _path(file_id: str, coffre: Coffre = PHOTOS) -> Path:
    # Deux niveaux de dossiers : pas des milliers de fichiers dans un seul.
    return storage_dir(coffre) / file_id[:2] / file_id


def _encrypt(file_id: str, data: bytes, coffre: Coffre = PHOTOS) -> bytes:
    nonce = secrets.token_bytes(NONCE_BYTES)
    return nonce + AESGCM(_key(coffre)).encrypt(nonce, data, file_id.encode())


def _decrypt(file_id: str, blob: bytes, coffre: Coffre = PHOTOS) -> bytes:
    return AESGCM(_key(coffre)).decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], file_id.encode())


def _write_atomically(path: Path, blob: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".envoi-")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(blob)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def write_new(
    db: Session,
    owner_account_id: int,
    purpose: str,
    content_type: str,
    data: bytes,
    *,
    duration_ms: int | None = None,
) -> StoredFile:
    """Chiffre et écrit un fichier déjà vérifié par l'appelant, dans le coffre
    de son usage, puis ajoute sa ligne à la session (sans valider)."""
    if purpose not in STORED_FILE_PURPOSES:
        raise ValueError(f"usage inconnu : {purpose}")
    coffre = coffre_of(purpose)
    file_id = secrets.token_hex(16)
    _write_atomically(_path(file_id, coffre), _encrypt(file_id, data, coffre))
    stored = StoredFile(
        id=file_id,
        owner_account_id=owner_account_id,
        purpose=purpose,
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        duration_ms=duration_ms,
        created_at=datetime.utcnow(),
    )
    db.add(stored)
    db.flush()
    return stored


def store_photo(db: Session, owner_account_id: int, data: bytes, purpose: str = "service_photo") -> StoredFile:
    """Vérifie, chiffre et écrit une photo ; ajoute sa ligne à la session.
    L'appelant valide (`commit`) : sans validation, le fichier écrit reste
    orphelin et n'est jamais servi."""
    if purpose != "service_photo":
        raise ValueError(f"usage inconnu : {purpose}")
    if not data:
        raise FileRefused("empty_file")
    if len(data) > MAX_PHOTO_BYTES:
        raise FileRefused("file_too_large", 413)
    content_type = sniff_image(data)
    if content_type is None:
        raise FileRefused("unsupported_file_type", 415)
    since = datetime.utcnow() - timedelta(days=1)
    recent = db.scalar(
        select(func.count())
        .select_from(StoredFile)
        .where(
            StoredFile.owner_account_id == owner_account_id,
            StoredFile.purpose == "service_photo",
            StoredFile.service_addition_id.is_(None),
            StoredFile.created_at >= since,
        )
    ) or 0
    if recent >= MAX_UNATTACHED_PER_DAY:
        raise FileRefused("too_many_files", 429)
    return write_new(db, owner_account_id, purpose, content_type, data)


def is_identity(stored: StoredFile) -> bool:
    """Pièce d'identité ou vidéo du visage : ne se lit que par les routes des
    vérificateurs (backend/app/identite.py), jamais par les routes générales."""
    return stored.purpose in IDENTITY_FILE_PURPOSES


def journaled_only(stored: StoredFile) -> bool:
    """Fichier qui ne s'ouvre que par la route de son dossier, avec une trace
    de chaque ouverture : pièces d'identité et vidéos (vérificateurs,
    backend/app/identite.py), documents d'entreprise (équipe,
    backend/app/organisations.py). Jamais par les routes générales."""
    return is_identity(stored) or stored.purpose == ORGANIZATION_DOCUMENT_PURPOSE


def read(stored: StoredFile) -> bytes:
    """Contenu déchiffré, vérifié contre l'empreinte enregistrée."""
    if stored.deleted_at is not None:
        raise FileRefused("file_deleted", 410)
    coffre = coffre_of(stored.purpose)
    try:
        data = _decrypt(stored.id, _path(stored.id, coffre).read_bytes(), coffre)
    except FileNotFoundError as exc:
        raise FileRefused("file_missing", 500) from exc
    if hashlib.sha256(data).hexdigest() != stored.sha256:
        raise FileRefused("file_corrupted", 500)
    return data


def erase(stored: StoredFile, now: datetime) -> None:
    """Effacement réel : le fichier chiffré disparaît du disque, la ligne
    garde seulement qu'il a existé (`deleted_at`), sans son empreinte.
    Idempotent : un fichier déjà effacé ne change pas. L'appelant valide."""
    _path(stored.id, coffre_of(stored.purpose)).unlink(missing_ok=True)
    if stored.deleted_at is None:
        stored.deleted_at = now
    stored.sha256 = None


def attach_to_addition(db: Session, owner_account_id: int, file_ids, addition_id: int) -> list[StoredFile]:
    """Joint des photos de la personne à sa demande. Chaque photo : à elle,
    pour cet usage, jamais déjà jointe ailleurs. Verrou sur les lignes : une
    photo ne part jamais dans deux demandes."""
    if not isinstance(file_ids, (list, tuple)) or any(not isinstance(value, str) for value in file_ids):
        raise FileRefused("invalid_photos")
    unique = list(dict.fromkeys(file_ids))
    if len(unique) != len(file_ids) or len(unique) > MAX_PHOTOS_PER_ADDITION:
        raise FileRefused("invalid_photos")
    if not unique:
        return []
    rows = list(
        db.scalars(select(StoredFile).where(StoredFile.id.in_(unique)).with_for_update().order_by(StoredFile.id))
    )
    by_id = {row.id: row for row in rows}
    for file_id in unique:
        row = by_id.get(file_id)
        if (
            row is None
            or row.owner_account_id != owner_account_id
            or row.purpose != "service_photo"
            or row.service_addition_id is not None
            or row.deleted_at is not None
        ):
            raise FileRefused("invalid_photos")
    for file_id in unique:
        by_id[file_id].service_addition_id = addition_id
    db.flush()
    return [by_id[file_id] for file_id in unique]


def photos_of_addition(db: Session, addition_id: int) -> list[StoredFile]:
    return list(
        db.scalars(
            select(StoredFile)
            .where(StoredFile.service_addition_id == addition_id, StoredFile.deleted_at.is_(None))
            .order_by(StoredFile.created_at, StoredFile.id)
        )
    )


if __name__ == "__main__":
    print(new_key())
