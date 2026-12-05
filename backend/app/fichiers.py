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
- **écriture atomique** : un fichier apparaît entier ou pas du tout ; hébergé,
  un identifiant déjà écrit n'est jamais réécrit (refus du bucket). La ligne en
  base n'est validée par l'appelant qu'après l'écriture réussie. Un fichier
  écrit sans ligne (transaction annulée) n'est jamais servi ;
- **lecture** : seuls les admins (routes /api/admin/files) ; la personne qui
  a envoyé la photo ne la relit pas par l'API (elle l'a sur son téléphone).

Emplacement, selon `APP_ENV` (une seule règle, sans choix ambigu) :

- **développement** (PC, tests) : un dossier, `FILES_DIR` (défaut
  `var/fichiers` à la racine du dépôt), et une clé créée une fois dans ce
  dossier (`.cle`) si `FILES_ENCRYPTION_KEY` est vide. Écriture : fichier
  temporaire, `fsync`, puis renommage ;
- **hébergé** (`test`, `production`) : un bucket Cloud Storage privé,
  `FILES_BUCKET`, et `FILES_ENCRYPTION_KEY` obligatoire. Le disque d'une
  instance Cloud Run s'efface à chaque redémarrage : `FILES_DIR` y est refusé.
  Le bucket n'est PAS monté comme un dossier : sur un bucket monté, le
  renommage est une copie suivie d'une suppression, donc pas atomique.
  L'écriture passe par l'API JSON de Cloud Storage, avec la condition
  `ifGenerationMatch=0` : l'objet est créé entier, une seule fois, ou la
  requête échoue. Le compte du backend peut créer et lire des objets, jamais
  les remplacer ni les supprimer (Terraform, module services).

Un service de stockage injoignable lève `StorageUnavailable` : l'appelant
annule sa transaction et répond 503, rien n'est enregistré à moitié.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import os
import secrets
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import httpx

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.models import STORED_FILE_PURPOSES, StoredFile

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


class StorageError(RuntimeError):
    """Stockage impossible à utiliser : l'appelant annule et répond 503."""


class StorageNotConfigured(StorageError):
    pass


class StorageUnavailable(StorageError):
    """Le service de stockage n'a pas répondu comme attendu (réseau, délai,
    erreur Google). Rien n'est considéré comme écrit."""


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
    return (os.getenv("APP_ENV", "developpement").strip() or "developpement") == "developpement"


def storage_dir() -> Path:
    """Dossier des fichiers, en développement seulement."""
    if not _development():
        raise StorageNotConfigured("hébergé, les fichiers vont dans FILES_BUCKET, jamais sur le disque")
    configured = os.getenv("FILES_DIR", "").strip()
    if configured:
        return Path(configured)
    return _repo_root() / "var" / "fichiers"


def _bucket() -> str:
    if os.getenv("FILES_DIR", "").strip():
        raise StorageNotConfigured("FILES_DIR ne sert qu'en développement")
    bucket = os.getenv("FILES_BUCKET", "").strip()
    if not bucket:
        raise StorageNotConfigured("FILES_BUCKET manquant")
    return bucket


def _key() -> bytes:
    configured = os.getenv("FILES_ENCRYPTION_KEY", "").strip()
    if configured:
        try:
            key = base64.urlsafe_b64decode(configured)
        except (binascii.Error, ValueError) as exc:
            raise StorageNotConfigured("FILES_ENCRYPTION_KEY illisible (base64 de 32 octets attendu)") from exc
        if len(key) != KEY_BYTES:
            raise StorageNotConfigured("FILES_ENCRYPTION_KEY doit faire 32 octets")
        return key
    if not _development():
        raise StorageNotConfigured("FILES_ENCRYPTION_KEY manquant")
    # Développement : une clé créée une fois, gardée à côté des fichiers.
    directory = storage_dir()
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
    """Clé à mettre dans FILES_ENCRYPTION_KEY : python -m backend.app.fichiers"""
    return base64.urlsafe_b64encode(secrets.token_bytes(KEY_BYTES)).decode()


def _path(file_id: str) -> Path:
    # Deux niveaux de dossiers : pas des milliers de fichiers dans un seul.
    return storage_dir() / file_id[:2] / file_id


def _encrypt(file_id: str, data: bytes) -> bytes:
    nonce = secrets.token_bytes(NONCE_BYTES)
    return nonce + AESGCM(_key()).encrypt(nonce, data, file_id.encode())


def _decrypt(file_id: str, blob: bytes) -> bytes:
    return AESGCM(_key()).decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], file_id.encode())


# --- Bucket Cloud Storage (hébergé) ---------------------------------------------

GCS_API = "https://storage.googleapis.com"
# Serveur de métadonnées de Google Cloud : jeton du compte de service de
# l'instance, sans aucune clé stockée nulle part.
METADATA_TOKEN_URL = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
TIMEOUT = httpx.Timeout(15.0, connect=5.0)
# Un jeton est renouvelé quand il lui reste moins que ça.
TOKEN_MARGIN_SECONDS = 300
OBJECT_PREFIX = "fichiers/"

_http_client: httpx.Client | None = None
_token_lock = threading.Lock()
_token: tuple[str, float] | None = None  # (jeton, expiration en temps monotone)


def _http() -> httpx.Client:
    """Seul accès réseau du module (remplacé par un faux Google dans les tests)."""
    global _http_client
    if _http_client is None:
        _http_client = httpx.Client(timeout=TIMEOUT)
    return _http_client


def _access_token() -> str:
    global _token
    with _token_lock:
        if _token is not None and _token[1] - time.monotonic() > TOKEN_MARGIN_SECONDS:
            return _token[0]
        try:
            response = _http().get(METADATA_TOKEN_URL, headers={"Metadata-Flavor": "Google"})
        except httpx.HTTPError as exc:
            raise StorageUnavailable("jeton Google injoignable") from exc
        if response.status_code != 200:
            raise StorageUnavailable(f"jeton Google refusé ({response.status_code})")
        try:
            body = response.json()
            token, expires_in = str(body["access_token"]), int(body["expires_in"])
        except (ValueError, KeyError, TypeError) as exc:
            raise StorageUnavailable("jeton Google illisible") from exc
        _token = (token, time.monotonic() + expires_in)
        return token


def _object_name(file_id: str) -> str:
    return OBJECT_PREFIX + file_id


def _write_to_bucket(bucket: str, file_id: str, blob: bytes) -> None:
    try:
        response = _http().post(
            f"{GCS_API}/upload/storage/v1/b/{quote(bucket, safe='')}/o",
            params={"uploadType": "media", "name": _object_name(file_id), "ifGenerationMatch": "0"},
            headers={"Authorization": f"Bearer {_access_token()}", "Content-Type": "application/octet-stream"},
            content=blob,
        )
    except httpx.HTTPError as exc:
        raise StorageUnavailable("bucket injoignable") from exc
    if response.status_code == 412:
        # L'objet existe déjà : jamais d'écrasement. Avec 128 bits aléatoires,
        # seule une erreur de programme peut y mener.
        raise StorageUnavailable("objet déjà présent, écriture refusée")
    if response.status_code != 200:
        raise StorageUnavailable(f"écriture refusée par le bucket ({response.status_code})")


def _read_from_bucket(bucket: str, file_id: str) -> bytes:
    try:
        response = _http().get(
            f"{GCS_API}/storage/v1/b/{quote(bucket, safe='')}/o/{quote(_object_name(file_id), safe='')}",
            params={"alt": "media"},
            headers={"Authorization": f"Bearer {_access_token()}"},
        )
    except httpx.HTTPError as exc:
        raise StorageUnavailable("bucket injoignable") from exc
    if response.status_code == 404:
        raise FileNotFoundError(file_id)
    if response.status_code != 200:
        raise StorageUnavailable(f"lecture refusée par le bucket ({response.status_code})")
    return response.content


# --- Écriture et lecture, quel que soit l'emplacement ------------------------------


def _write_new(file_id: str, blob: bytes) -> None:
    if _development():
        _write_atomically(_path(file_id), blob)
    else:
        _write_to_bucket(_bucket(), file_id, blob)


def _read_blob(file_id: str) -> bytes:
    if _development():
        return _path(file_id).read_bytes()
    return _read_from_bucket(_bucket(), file_id)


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


def store_photo(db: Session, owner_account_id: int, data: bytes, purpose: str = "service_photo") -> StoredFile:
    """Vérifie, chiffre et écrit une photo ; ajoute sa ligne à la session.
    L'appelant valide (`commit`) : sans validation, le fichier écrit reste
    orphelin et n'est jamais servi."""
    if purpose not in STORED_FILE_PURPOSES:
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
            StoredFile.service_addition_id.is_(None),
            StoredFile.created_at >= since,
        )
    ) or 0
    if recent >= MAX_UNATTACHED_PER_DAY:
        raise FileRefused("too_many_files", 429)

    file_id = secrets.token_hex(16)
    _write_new(file_id, _encrypt(file_id, data))
    stored = StoredFile(
        id=file_id,
        owner_account_id=owner_account_id,
        purpose=purpose,
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        created_at=datetime.utcnow(),
    )
    db.add(stored)
    db.flush()
    return stored


def read(stored: StoredFile) -> bytes:
    """Contenu déchiffré, vérifié contre l'empreinte enregistrée."""
    if stored.deleted_at is not None:
        raise FileRefused("file_deleted", 410)
    try:
        data = _decrypt(stored.id, _read_blob(stored.id))
    except FileNotFoundError as exc:
        raise FileRefused("file_missing", 500) from exc
    if hashlib.sha256(data).hexdigest() != stored.sha256:
        raise FileRefused("file_corrupted", 500)
    return data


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
