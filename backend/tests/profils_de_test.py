"""Profils de test : créés par les règles de `profils`, comme en vrai.

Une base créée par `create_all` seul n'a pas de catalogue : il est rempli ici
au besoin, avec le contenu de la migration (`catalogue_initial`)."""

import secrets
from datetime import datetime

from sqlalchemy import text

from backend.app import catalogue_initial, ledger, profils


def ensure_catalogue(db) -> None:
    if not db.execute(text("SELECT COUNT(*) FROM services")).scalar_one():
        catalogue_initial.remplir(db.connection())
        db.flush()


def client(db, telegram_id: int, first_name: str = "Client", language: str = "fr") -> int:
    """Profil client d'une personne connue par Telegram. Renvoie son compte."""
    account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id, create=True)
    profils.save_client_profile(db, account_id, first_name=first_name)
    profils.set_language(db, account_id, language)
    db.commit()
    return account_id


def provider(
    db,
    telegram_id: int,
    full_name: str = "Prestataire",
    *,
    services=("service_plomberie",),
    communes=("Gombe",),
    verified: bool = True,
    language: str = "fr",
    phone_number: str | None = None,
    **stats,
):
    """Profil prestataire (vérifié par défaut, donc disponible). `stats` :
    colonnes à fixer ensuite (note, missions, badge...)."""
    ensure_catalogue(db)
    account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id, create=True)
    profile, _ = profils.register_provider(
        db, account_id, full_name=full_name, phone_number=phone_number, services=list(services), communes=list(communes)
    )
    profils.set_language(db, account_id, language)
    if verified:
        identite_acceptee(db, account_id)
        profile = profils.verify_provider(db, account_id)
    for name, value in stats.items():
        setattr(profile, name, value)
    db.commit()
    return profile


def alerted(db, telegram_ids, service: str = "service_plomberie", commune: str = "Gombe") -> None:
    """Ces personnes sont des prestataires vérifiés et disponibles pour ce
    service dans cette commune : le backend les choisira à la création d'une
    mission. Un profil existant garde ses services et communes, complétés."""
    ensure_catalogue(db)
    for telegram_id in telegram_ids:
        existing = provider_of(db, telegram_id)
        if existing is None:
            provider(db, telegram_id, f"Prestataire {telegram_id}", services=(service,), communes=(commune,))
            continue
        account_id = existing.account_id
        if service not in profils.provider_services(db, account_id):
            add_service(db, account_id, service)
        communes = list(dict.fromkeys([*profils.provider_communes(db, account_id), commune]))
        profils.set_provider_communes(db, account_id, communes)
        db.commit()


def add_service(db, account_id: int, service: str) -> None:
    """Service de plus pour un prestataire : comme en vrai, demande puis
    approbation de l'équipe quand il est vérifié."""
    if profils.is_verified(profils.provider_profile(db, account_id)):
        addition = profils.request_service_addition(db, account_id, service)
        profils.decide_service_addition(db, addition.id, True, None)
    else:
        profils.set_provider_services(db, account_id, [*profils.provider_services(db, account_id), service])
    db.commit()


def admin(db, telegram_id: int):
    from backend.app import admins

    return admins.grant(db, telegram_id, "Admin de test")


def provider_of(db, telegram_id: int):
    return profils.provider_profile(db, ledger.account_id_for(db, ledger.TELEGRAM, telegram_id))


def client_of(db, telegram_id: int):
    return profils.client_profile(db, ledger.account_id_for(db, ledger.TELEGRAM, telegram_id))


def provider_without_telegram(db, full_name: str = "Entreprise sans Telegram", **options):
    """Prestataire vérifié dont le compte n'a aucune identité Telegram (une
    entreprise, un utilisateur de l'app) : il est désigné par son compte."""
    ensure_catalogue(db)
    account = ledger.NexisAccount()
    db.add(account)
    db.flush()
    services = options.pop("services", ("service_plomberie",))
    communes = options.pop("communes", ("Gombe",))
    profils.register_provider(db, account.id, full_name=full_name, phone_number=None, services=list(services), communes=list(communes))
    profile = verify(db, account.id)
    db.commit()
    return profile


def payout_destination(db, account_id: int, phone: str = "+243970000000", operator: str = "airtel") -> int:
    """Numéro de retrait enregistré par la personne ; utilisable tout de
    suite si c'est le premier du compte. Renvoie son identifiant."""
    from backend.app import destinations

    return destinations.add_destination(db, account_id=account_id, operator=operator, phone=phone).id


def quote_facts(name: str = "Prestataire") -> dict:
    """Faits figés d'un devis écrit directement en base (sans crud)."""
    names = {"fr": "Plomberie", "ln": "Plomberie", "en": "Plumbing"}
    return {
        "issuer": {"kind": "individual", "name": name}, "service": names, "specialty": None, "commune": "Gombe",
        "valid_until": "2026-12-27T12:00:00", "terms": [],
    }


def identite_acceptee(db, account_id: int, *, photo: bool = True):
    """Identité de cette personne acceptée par l'équipe, comme après une revue
    dans la console (pièce + vidéo envoyées depuis l'app), et, sauf
    `photo=False`, sa photo de profil acceptée aussi : les deux sont exigées
    pour activer un prestataire. Les fichiers sont déjà effacés : aucun test
    d'ici ne les lit (test_identite.py et test_photos_profil.py couvrent
    l'envoi, la lecture et l'effacement). Rien si c'est déjà fait."""
    # Importés à l'appel : des tests rechargent les modèles du backend.
    from backend.app import identite
    from backend.app.models import Device, IdentitySubmission, StoredFile

    if photo:
        photo_acceptee(db, account_id)
    if identite.personne_verifiee(db, account_id):
        return None
    now = datetime.utcnow()
    device = Device(
        account_id=account_id, platform="android", public_key="cle-de-test", key_thumbprint=secrets.token_hex(32),
        attestation="unverified", app_version="1.0.0", created_at=now, money_unlocked_at=now,
    )
    db.add(device)
    files = {}
    for usage, content_type in (("recto", "image/jpeg"), ("verso", "image/jpeg"), ("video", "video/mp4")):
        stored = StoredFile(
            id=secrets.token_hex(16), owner_account_id=account_id, purpose=f"identity_{usage}", content_type=content_type,
            size_bytes=1, duration_ms=8_000 if usage == "video" else None, created_at=now, deleted_at=now,
        )
        db.add(stored)
        files[usage] = stored.id
    db.flush()
    submission = IdentitySubmission(
        account_id=account_id, document_type="voter_card", recto_file_id=files["recto"], verso_file_id=files["verso"],
        video_file_id=files["video"], head_turns="left,right", video_duration_ms=8_000, device_id=device.id,
        platform="android", app_version="1.0.0", attestation_source="google_play_integrity", status="approved",
        created_at=now, decided_by_account_id=account_id, decided_at=now,
    )
    db.add(submission)
    db.flush()
    return submission


def photo_acceptee(db, account_id: int):
    """Photo de profil de cette personne acceptée par un vérificateur (comparée
    à sa pièce). Rien si elle en a déjà une acceptée."""
    from backend.app import photos_profil
    from backend.app.models import ProfilePhoto, StoredFile

    if photos_profil.photo_verifiee(db, account_id):
        return None
    now = datetime.utcnow()
    stored = StoredFile(
        id=secrets.token_hex(16), owner_account_id=account_id, purpose="profile_photo", content_type="image/jpeg",
        size_bytes=1, created_at=now, deleted_at=now,
    )
    db.add(stored)
    db.flush()
    photo = ProfilePhoto(
        account_id=account_id, file_id=stored.id, status="approved", created_at=now,
        decided_by_account_id=account_id, decided_at=now,
    )
    db.add(photo)
    db.flush()
    return photo


def verify(db, account_id: int):
    """Activation par l'équipe d'un prestataire dont l'identité et la photo
    sont acceptées, comme en vrai (l'identité d'abord, puis le profil)."""
    identite_acceptee(db, account_id)
    return profils.verify_provider(db, account_id)
