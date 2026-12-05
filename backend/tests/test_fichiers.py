"""Fichiers gardés par le backend (backend/app/fichiers.py) : type réel lu
dans le contenu, taille bornée, chiffrement lié à l'identifiant, lecture
vérifiée, configuration obligatoire hors développement."""

import base64
import os

import httpx
import pytest
from cryptography.exceptions import InvalidTag
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.app import fichiers, ledger
from backend.tests import profils_de_test

StoredFile = fichiers.StoredFile
JPEG = b"\xff\xd8\xff\xe0" + b"realisation" * 20
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 20


@pytest.fixture
def db(backend_db_url, tmp_path, monkeypatch):
    monkeypatch.setenv("FILES_DIR", str(tmp_path / "fichiers"))
    monkeypatch.delenv("FILES_ENCRYPTION_KEY", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    engine = create_engine(backend_db_url, future=True)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    StoredFile.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    profils_de_test.ensure_catalogue(session)
    session.commit()
    yield session
    session.close()
    engine.dispose()


def owner(db, telegram_id=7):
    account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id, create=True)
    db.commit()
    return account_id


def refused(code, action, *args):
    with pytest.raises(fichiers.FileRefused) as raised:
        action(*args)
    assert raised.value.code == code


def test_the_real_type_comes_from_the_content_never_the_name():
    assert [fichiers.sniff_image(data) for data in (JPEG, PNG, WEBP)] == ["image/jpeg", "image/png", "image/webp"]
    assert fichiers.sniff_image(b"<svg onload=alert(1)>") is None
    assert fichiers.sniff_image(b"GIF89a....") is None


def test_a_photo_is_stored_encrypted_and_read_back_intact(db):
    stored = fichiers.store_photo(db, owner(db), JPEG)
    db.commit()
    assert (stored.content_type, stored.size_bytes, len(stored.id)) == ("image/jpeg", len(JPEG), 32)
    on_disk = fichiers._path(stored.id).read_bytes()
    assert b"realisation" not in on_disk, "jamais en clair sur le disque"
    assert fichiers.read(stored) == JPEG


def test_refusals_write_nothing(db):
    account_id = owner(db)
    refused("empty_file", fichiers.store_photo, db, account_id, b"")
    refused("unsupported_file_type", fichiers.store_photo, db, account_id, b"%PDF-1.7 ...")
    refused("file_too_large", fichiers.store_photo, db, account_id, b"\xff\xd8\xff" + b"0" * fichiers.MAX_PHOTO_BYTES)
    db.rollback()
    assert db.query(StoredFile).count() == 0
    assert not any(path.is_file() and not path.name.startswith(".") for path in fichiers.storage_dir().rglob("*"))


def test_a_file_copied_under_another_id_does_not_decrypt(db):
    first = fichiers.store_photo(db, owner(db), JPEG)
    second = fichiers.store_photo(db, owner(db), PNG)
    db.commit()
    fichiers._path(second.id).write_bytes(fichiers._path(first.id).read_bytes())
    with pytest.raises(InvalidTag):
        fichiers.read(second)


def test_a_missing_or_deleted_file_is_never_served(db):
    stored = fichiers.store_photo(db, owner(db), JPEG)
    db.commit()
    os.remove(fichiers._path(stored.id))
    refused("file_missing", fichiers.read, stored)
    stored.deleted_at = stored.created_at
    refused("file_deleted", fichiers.read, stored)


def test_unattached_uploads_are_capped_per_day(db, monkeypatch):
    monkeypatch.setattr(fichiers, "MAX_UNATTACHED_PER_DAY", 2)
    account_id = owner(db)
    for _ in range(2):
        fichiers.store_photo(db, account_id, JPEG)
    db.commit()
    refused("too_many_files", fichiers.store_photo, db, account_id, JPEG)
    fichiers.store_photo(db, owner(db, 8), JPEG)


class FakeGoogle:
    """Faux serveur de métadonnées et faux Cloud Storage (API JSON), avec la
    même règle que le vrai : ifGenerationMatch=0 refuse un objet existant."""

    def __init__(self, token_lifetime=3600):
        self.objects: dict[str, bytes] = {}
        self.token_requests = 0
        self.token_lifetime = token_lifetime
        self.down = False
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.down:
            raise httpx.ConnectError("coupé", request=request)
        if request.url.host == "metadata.google.internal":
            assert request.headers["Metadata-Flavor"] == "Google"
            self.token_requests += 1
            return httpx.Response(200, json={"access_token": f"jeton-{self.token_requests}", "expires_in": self.token_lifetime})
        assert request.headers["Authorization"].startswith("Bearer jeton-")
        if request.method == "POST" and request.url.path == f"/upload/storage/v1/b/{BUCKET}/o":
            params = request.url.params
            assert (params["uploadType"], params["ifGenerationMatch"]) == ("media", "0")
            if params["name"] in self.objects:
                return httpx.Response(412)
            self.objects[params["name"]] = request.content
            return httpx.Response(200, json={"name": params["name"]})
        prefix = f"/storage/v1/b/{BUCKET}/o/"
        if request.method == "GET" and request.url.path.startswith(prefix) and request.url.params["alt"] == "media":
            name = request.url.path[len(prefix):]
            if name not in self.objects:
                return httpx.Response(404)
            return httpx.Response(200, content=self.objects[name])
        return httpx.Response(400)


BUCKET = "nexis-test-fichiers"


@pytest.fixture
def google(db, monkeypatch):
    """Environnement hébergé : bucket et clé, faux Google derrière."""
    fake = FakeGoogle()
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.delenv("FILES_DIR")
    monkeypatch.setenv("FILES_BUCKET", BUCKET)
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())
    monkeypatch.setattr(fichiers, "_http_client", httpx.Client(transport=httpx.MockTransport(fake)))
    monkeypatch.setattr(fichiers, "_token", None)
    return fake


def test_outside_development_the_storage_must_be_configured(db, monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("FILES_DIR")
    with pytest.raises(fichiers.StorageNotConfigured):
        fichiers.store_photo(db, owner(db), JPEG)
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", fichiers.new_key())
    with pytest.raises(fichiers.StorageNotConfigured, match="FILES_BUCKET manquant"):
        fichiers.store_photo(db, owner(db), JPEG)
    # Le disque d'une instance hébergée s'efface : un dossier y est refusé,
    # même avec un bucket.
    monkeypatch.setenv("FILES_DIR", str(tmp_path / "prod"))
    monkeypatch.setenv("FILES_BUCKET", BUCKET)
    with pytest.raises(fichiers.StorageNotConfigured, match="FILES_DIR"):
        fichiers.store_photo(db, owner(db), JPEG)
    monkeypatch.delenv("FILES_DIR")
    monkeypatch.setenv("FILES_ENCRYPTION_KEY", base64.urlsafe_b64encode(b"court").decode())
    with pytest.raises(fichiers.StorageNotConfigured):
        fichiers.store_photo(db, owner(db), JPEG)
    db.rollback()
    assert not (tmp_path / "prod").exists(), "hors développement, rien sur le disque, ni fichier ni clé"


def test_hosted_a_photo_goes_encrypted_to_the_bucket_and_reads_back(db, google):
    stored = fichiers.store_photo(db, owner(db), JPEG)
    db.commit()
    blob = google.objects[f"fichiers/{stored.id}"]
    assert b"realisation" not in blob, "jamais en clair dans le bucket"
    assert fichiers.read(stored) == JPEG
    # Un seul jeton pour l'écriture et la lecture : il est gardé jusqu'à
    # son expiration.
    assert google.token_requests == 1


def test_hosted_an_existing_object_is_never_overwritten(db, google, monkeypatch):
    first = fichiers.store_photo(db, owner(db), JPEG)
    db.commit()
    original = google.objects[f"fichiers/{first.id}"]
    monkeypatch.setattr(fichiers.secrets, "token_hex", lambda _n: first.id)
    with pytest.raises(fichiers.StorageUnavailable):
        fichiers.store_photo(db, owner(db), PNG)
    db.rollback()
    assert google.objects[f"fichiers/{first.id}"] == original
    assert fichiers.read(first) == JPEG


def test_hosted_an_unreachable_bucket_records_nothing(db, google):
    account_id = owner(db)
    google.down = True
    with pytest.raises(fichiers.StorageUnavailable):
        fichiers.store_photo(db, account_id, JPEG)
    db.rollback()
    assert db.query(StoredFile).count() == 0 and google.objects == {}


def test_hosted_a_missing_object_or_a_refused_read_is_never_served_as_content(db, google):
    stored = fichiers.store_photo(db, owner(db), JPEG)
    db.commit()
    del google.objects[f"fichiers/{stored.id}"]
    refused("file_missing", fichiers.read, stored)
    google.down = True
    with pytest.raises(fichiers.StorageUnavailable):
        fichiers.read(stored)


def test_hosted_the_token_is_renewed_before_it_expires(db, google):
    google.token_lifetime = fichiers.TOKEN_MARGIN_SECONDS  # déjà dans la marge dès la requête suivante
    fichiers.store_photo(db, owner(db), JPEG)
    fichiers.store_photo(db, owner(db, 8), JPEG)
    db.commit()
    assert google.token_requests == 2
