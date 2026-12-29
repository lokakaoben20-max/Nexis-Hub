"""Profils clients et prestataires : seule source des règles.

Le backend est la seule mémoire des profils (chantier « profils au backend »).
Tout se range par compte Nexis (`accounts.id`) : un profil client et un
profil prestataire au plus par compte, quel que soit le canal. Les fonctions
ci-dessous écrivent dans la session sans la valider : l'appelant (une route)
fait `commit()` une fois toute la demande appliquée, ou `rollback()` sur un
refus. Un refus est toujours un `ProfileRefused`, avec un code stable que les
canaux traduisent.

Statuts d'un prestataire (contrainte `ck_provider_profiles_verified_status`) :

    (inscription) ──> pending_verification ──admin──> available (vérifié)
                              │  ^                       ↕ la personne
                         admin│  │réinscription        offline
                              v  │                       │
                           rejected            available ──3 refus──> paused
                                               paused ──la personne──> available / offline

La suspension par l'admin est un drapeau à part : elle ne change pas le
statut, qui est retrouvé tel quel au rétablissement. Une réinscription ou une
modification de profil ne change jamais le statut d'un prestataire vérifié.

Éligible à une mission = vérifié, `available`, non suspendu, qui propose ce
service dans cette commune, et qui n'est pas le client lui-même.
"""

import logging
import unicodedata
from datetime import datetime

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from backend.app import app_auth, conditions, fichiers
from backend.app.models import (
    MISSION_MODES,
    REMOTE_MODE,
    PROVIDER_STATUSES,
    ClientProfile,
    Commune,
    NexisAccount,
    PlaceType,
    ProviderCommune,
    ProviderPlaceType,
    ProviderProfile,
    ProviderService,
    ProviderServiceAddition,
    ProviderSpecialty,
    Service,
    Specialty,
)

def _photos():
    """Règle « photo de profil vérifiée » (backend/app/photos_profil.py),
    importée à l'appel : `photos_profil` lit les profils."""
    from backend.app import photos_profil

    return photos_profil


def _identite():
    """Règle « personne vérifiée » (backend/app/identite.py), importée à
    l'appel : `identite` lit les profils."""
    from backend.app import identite

    return identite


def _events():
    """Notifications écrites avec la décision (backend/app/evenements.py),
    importé ici à l'appel : `evenements` lit les profils."""
    from backend.app import evenements

    return evenements


logger = logging.getLogger(__name__)

LANGUAGES = ("fr", "ln", "en")
MAX_NAME_LENGTH = 100
MAX_PSEUDO_LENGTH = 40
# Services dont une personne dit avoir souvent besoin, à l'inscription.
MAX_NEEDS = 30
MAX_PHONE_LENGTH = 50
MAX_FILE_ID_LENGTH = 255
MAX_PORTFOLIO_FILES = 20

# Statuts qu'un prestataire vérifié se donne lui-même.
SELF_STATUSES = ("available", "offline")
# Au 3e refus de mission d'affilée, le prestataire disponible passe en pause.
MAX_CONSECUTIVE_DECLINES = 3

# Un prestataire propose au plus MAX_PROVIDER_SERVICES services, et jamais un
# service de PROVIDER_EXCLUDED_SERVICES (« Autre service » ne dit rien de son
# métier ; s'il manque le sien, il le propose). Décision de Ben, 2026-11-15.
# Un profil d'avant la règle garde ce qu'il a : il peut retirer, pas ajouter.
MAX_PROVIDER_SERVICES = 3
PROVIDER_EXCLUDED_SERVICES = ("service_autre",)
# Un client ne crée plus de mission « Autre service » : un besoin hors
# catalogue part à l'équipe (crud.create_client_request). Les anciennes
# missions gardent leur service.
CLIENT_EXCLUDED_SERVICES = ("service_autre",)
# Un prestataire vérifié n'ajoute pas un service lui-même : il envoie une
# demande que l'équipe approuve, comme à l'inscription (décision de Ben,
# 2026-11-15). Les demandes en attente comptent dans la limite.
MAX_ADDITION_DESCRIPTION_LENGTH = 500
MAX_ADMIN_NOTE_LENGTH = 500

# Classement des prestataires éligibles.
BADGE_SCORES = {"partner": 30, "expert": 20, "premium": 10, "verified": 5, "pending": 0}
# Nombre de missions terminées à partir duquel le taux de succès devient un
# signal exploitable (en dessous, il n'est pas représentatif).
MIN_MISSIONS_FOR_SUCCESS_BONUS = 3


class ProfileRefused(ValueError):
    """Refus métier sur un profil : code stable pour le canal."""

    def __init__(self, code: str, http_status: int = 409):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def _now() -> datetime:
    return datetime.utcnow()


# --- Catalogue ---------------------------------------------------------------


def active_services(db: Session) -> list[Service]:
    return db.query(Service).filter(Service.is_active.is_(True)).order_by(Service.position).all()


def service_label(service: Service, language: str) -> str:
    return {"fr": service.name_fr, "ln": service.name_ln, "en": service.name_en}.get(language, service.name_fr)


def communes(db: Session) -> list[str]:
    return [commune.name for commune in db.query(Commune).order_by(Commune.position).all()]


def _checked_services(db: Session, service_keys) -> list[str]:
    keys = _unique_strings(service_keys, "invalid_services")
    if not keys:
        raise ProfileRefused("services_required", 400)
    known = {service.key for service in active_services(db)}
    if any(key not in known for key in keys):
        raise ProfileRefused("unknown_service", 400)
    return keys


def _checked_provider_services(db: Session, service_keys, current: list[str]) -> list[str]:
    """Services d'un prestataire : ceux du catalogue, au plus
    MAX_PROVIDER_SERVICES, sans service exclu. `current` = ses services
    actuels : un service exclu qu'il a déjà, ou une liste déjà trop longue,
    reste accepté tant que la demande n'ajoute rien."""
    keys = _checked_services(db, service_keys)
    added = [key for key in keys if key not in current]
    if any(key in PROVIDER_EXCLUDED_SERVICES for key in added):
        raise ProfileRefused("service_not_for_providers", 400)
    if len(keys) > MAX_PROVIDER_SERVICES and added:
        raise ProfileRefused("too_many_services", 400)
    return keys


def _current_services(db: Session, account_id: int) -> list[str]:
    return [
        row.service_key
        for row in db.query(ProviderService).filter(ProviderService.account_id == account_id).all()
    ]


def _checked_communes(db: Session, commune_names) -> list[str]:
    names = _unique_strings(commune_names, "invalid_communes")
    if not names:
        raise ProfileRefused("communes_required", 400)
    known = set(communes(db))
    if any(name not in known for name in names):
        raise ProfileRefused("unknown_commune", 400)
    return names


def _unique_strings(values, refusal: str) -> list[str]:
    if not isinstance(values, (list, tuple)) or any(not isinstance(value, str) for value in values):
        raise ProfileRefused(refusal, 400)
    unique = []
    for value in values:
        if value not in unique:
            unique.append(value)
    return unique


def _checked_name(name) -> str:
    name = " ".join(str(name or "").split())
    if not name or len(name) > MAX_NAME_LENGTH:
        raise ProfileRefused("invalid_name", 400)
    return name


def _checked_pseudo(pseudo) -> str | None:
    """Pseudo propre, ou `None` s'il est vide. Une ligne ; les caractères de
    contrôle et de mise en forme invisible (sens d'écriture, espaces de
    largeur nulle), qui serviraient à se faire passer pour un autre, sont
    retirés plutôt que refusés : un emoji composé en contient aussi."""
    visible = "".join(" " if letter.isspace() else letter for letter in str(pseudo)
                      if letter.isspace() or unicodedata.category(letter) not in ("Cc", "Cf", "Co", "Cs", "Cn"))
    pseudo = " ".join(visible.split())
    if not pseudo:
        return None
    if len(pseudo) > MAX_PSEUDO_LENGTH:
        raise ProfileRefused("invalid_pseudo", 400)
    return pseudo


def _checked_needs(db: Session, service_keys) -> list[str]:
    """Services choisis, sans doublon, dans l'ordre de la personne. Un service
    inconnu, retiré ou qu'un client ne peut pas demander est refusé."""
    keys = _unique_strings(service_keys, "invalid_services")
    offered = {service.key for service in active_services(db)} - set(CLIENT_EXCLUDED_SERVICES)
    if len(keys) > MAX_NEEDS or any(key not in offered for key in keys):
        raise ProfileRefused("unknown_service", 400)
    return keys


def _checked_phone(phone) -> str | None:
    if phone is None:
        return None
    phone = str(phone).strip()
    if not phone:
        return None
    if len(phone) > MAX_PHONE_LENGTH:
        raise ProfileRefused("invalid_phone", 400)
    return phone


def _checked_language(language) -> str:
    if language not in LANGUAGES:
        raise ProfileRefused("invalid_language", 400)
    return language


def _checked_file_id(file_id) -> str:
    if not isinstance(file_id, str) or not file_id or len(file_id) > MAX_FILE_ID_LENGTH:
        raise ProfileRefused("invalid_document", 400)
    return file_id


# --- Compte ------------------------------------------------------------------


def _locked_account(db: Session, account_id: int) -> NexisAccount:
    account = db.get(NexisAccount, account_id, with_for_update=True)
    if account is None:
        raise ProfileRefused("account_not_found", 404)
    return account


def _add_role(account: NexisAccount, role: str) -> None:
    account.roles = sorted(set(account.roles or []) | {role})


def language_of(db: Session, account_id: int | None) -> str:
    """Langue de la personne ; « fr » pour un compte inconnu."""
    account = db.get(NexisAccount, account_id) if account_id is not None else None
    return account.language if account is not None and account.language in LANGUAGES else "fr"


def set_language(db: Session, account_id: int, language: str) -> NexisAccount:
    """Une seule langue par personne, pour tous ses rôles et canaux."""
    account = _locked_account(db, account_id)
    account.language = _checked_language(language)
    return account


def record_proven_phone(db: Session, account_id: int, phone_number: str | None) -> None:
    """Numéro prouvé par le canal (contact de l'expéditeur sur Telegram) :
    enregistré sur le compte. Un numéro déjà prouvé sur un autre compte reste
    où il est (`app_auth.prove_phone`, qui journalise le conflit)."""
    if not phone_number:
        return
    try:
        app_auth.prove_phone(db, account_id, phone_number)
    except app_auth.AuthError:
        return


# --- Client ------------------------------------------------------------------


def client_profile(db: Session, account_id: int | None) -> ClientProfile | None:
    return db.get(ClientProfile, account_id) if account_id is not None else None


def save_client_profile(db: Session, account_id: int, *, first_name, phone_number=None) -> tuple[ClientProfile, bool]:
    """Crée ou met à jour le profil client. Renvoie (profil, créé)."""
    account = _locked_account(db, account_id)
    first_name = _checked_name(first_name)
    phone_number = _checked_phone(phone_number)
    profile = db.get(ClientProfile, account_id)
    created = profile is None
    if created:
        profile = ClientProfile(account_id=account_id, created_at=_now())
        db.add(profile)
    profile.first_name = first_name
    if phone_number is not None:
        profile.phone_number = phone_number
    profile.updated_at = _now()
    _add_role(account, "client")
    db.flush()
    return profile, created


def known_needs(db: Session, profile: ClientProfile) -> list[str]:
    """Les besoins gardés qui sont encore au catalogue."""
    active = {service.key for service in active_services(db)}
    return [key for key in profile.needs or [] if key in active]


def save_app_client_profile(
    db: Session, account_id: int, *, first_name, last_name, commune, pseudo=None, needs=None
) -> tuple[ClientProfile, bool]:
    """Inscription ou mise à jour du client depuis l'app : prénom, nom et
    commune, tous obligatoires ; pseudo et besoins facultatifs (`None` : on
    n'y touche pas). Renvoie (profil, créé). Rejouer la même demande ne change
    rien d'autre que la date de mise à jour."""
    account = _locked_account(db, account_id)
    first_name = _checked_name(first_name)
    last_name = _checked_name(last_name)
    if not isinstance(commune, str) or commune not in communes(db):
        raise ProfileRefused("unknown_commune", 400)
    new_pseudo = _checked_pseudo(pseudo) if pseudo is not None else None
    new_needs = _checked_needs(db, needs) if needs is not None else None
    profile = db.get(ClientProfile, account_id)
    created = profile is None
    if created:
        profile = ClientProfile(account_id=account_id, created_at=_now(), needs=[])
        db.add(profile)
    profile.first_name = first_name
    profile.last_name = last_name
    profile.commune = commune
    if pseudo is not None:
        profile.pseudo = new_pseudo
    if new_needs is not None:
        profile.needs = new_needs
    profile.updated_at = _now()
    _add_role(account, "client")
    db.flush()
    return profile, created


def rename_client(db: Session, account_id: int, first_name) -> ClientProfile:
    profile = db.get(ClientProfile, account_id, with_for_update=True)
    if profile is None:
        raise ProfileRefused("client_not_found", 404)
    profile.first_name = _checked_name(first_name)
    profile.updated_at = _now()
    db.flush()
    return profile


# --- Prestataire : lecture ---------------------------------------------------


def provider_profile(db: Session, account_id: int | None) -> ProviderProfile | None:
    return db.get(ProviderProfile, account_id) if account_id is not None else None


def _locked_provider(db: Session, account_id: int | None) -> ProviderProfile:
    provider = db.get(ProviderProfile, account_id, with_for_update=True) if account_id is not None else None
    if provider is None:
        raise ProfileRefused("provider_not_found", 404)
    return provider


def provider_place_types(db: Session, account_id: int) -> list[str]:
    saved = set(db.scalars(select(ProviderPlaceType.place_type).where(ProviderPlaceType.account_id == account_id)))
    return [place.value for place in PlaceType if place.value in saved]


def set_provider_place_types(db: Session, account_id: int, places: list[PlaceType]) -> None:
    profile = db.get(ProviderProfile, account_id, with_for_update=True, populate_existing=True)
    if profile is None:
        raise ProfileRefused("provider_not_found", 404)
    chosen = {PlaceType(place) for place in places}
    if PlaceType.INDUSTRIAL_SITE in chosen:
        # Ce profil est celui d'une personne. Les entreprises auront leur propre preuve serveur.
        raise ProfileRefused("verified_company_required", 403)
    if any(not set(item["place_types"]).issubset(chosen) for item in provider_specialties(db, account_id)):
        raise ProfileRefused("place_used_by_specialty", 422)
    existing = {
        row.place_type: row
        for row in db.scalars(select(ProviderPlaceType).where(ProviderPlaceType.account_id == account_id))
    }
    for place, row in existing.items():
        if place not in chosen:
            db.delete(row)
    for place in chosen - existing.keys():
        db.add(ProviderPlaceType(account_id=account_id, place_type=place.value))


def provider_services(db: Session, account_id: int) -> list[str]:
    return list(
        db.scalars(
            select(ProviderService.service_key)
            .join(Service, Service.key == ProviderService.service_key)
            .where(ProviderService.account_id == account_id)
            .order_by(Service.position)
        )
    )


# L'ordre stable du registre ne dépend pas des langues ni du téléphone.
_PROVIDER_MODES = MISSION_MODES


def provider_specialties(db: Session, account_id: int) -> list[dict]:
    rows = db.scalars(
        select(ProviderSpecialty)
        .where(ProviderSpecialty.account_id == account_id)
        .order_by(ProviderSpecialty.service_key, ProviderSpecialty.specialty_code)
    )
    return [
        {
            "service_key": row.service_key, "specialty_code": row.specialty_code,
            "modes": row.modes, "place_types": row.place_types,
        }
        for row in rows
    ]


def set_provider_specialties(db: Session, account_id: int, selections: list[dict]) -> None:
    """Applique toutes les compétences dans la transaction du profil."""
    _locked_provider(db, account_id)
    services = set(provider_services(db, account_id))
    saved = {}
    for choice in selections:
        service_key, code = choice["service_key"], choice["specialty_code"]
        key = (service_key, code)
        if service_key not in services or key in saved:
            raise ProfileRefused("provider_specialty_invalid_selection", 422)
        catalog = db.get(Specialty, key)
        if catalog is None or not catalog.is_active or not catalog.modes or catalog.diagnostic is None:
            raise ProfileRefused("provider_specialty_unavailable", 422)
        modes = choice["modes"]
        if not modes or len(set(modes)) != len(modes) or not set(modes).issubset(catalog.modes):
            raise ProfileRefused("provider_specialty_modes_invalid", 422)
        places = choice["place_types"]
        if len(set(places)) != len(places) or (("sur_place" in modes) != bool(places)):
            raise ProfileRefused("provider_specialty_places_invalid", 422)
        if PlaceType.INDUSTRIAL_SITE in places:
            raise ProfileRefused("verified_company_required", 403)
        saved[key] = (
            [mode for mode in _PROVIDER_MODES if mode in modes],
            [place.value for place in PlaceType if place in places],
        )

    # Quand un canal transmet ces données, il fournit au moins une compétence
    # pour chaque service dont le catalogue comporte des spécialités publiées.
    required = set(db.scalars(
        select(Specialty.service_key).where(
            Specialty.service_key.in_(services), Specialty.is_active,
            Specialty.modes.is_not(None), Specialty.diagnostic.is_not(None),
        ).distinct()
    ))
    if not required.issubset({service_key for service_key, _ in saved}):
        raise ProfileRefused("provider_specialty_required", 422)

    current = {
        (item.service_key, item.specialty_code): item
        for item in db.scalars(select(ProviderSpecialty).where(ProviderSpecialty.account_id == account_id))
    }
    for key, row in current.items():
        if key not in saved:
            db.delete(row)
        else:
            row.modes, row.place_types = saved[key]
    for (service_key, code), (modes, places) in saved.items():
        if (service_key, code) not in current:
            db.add(ProviderSpecialty(
                account_id=account_id, service_key=service_key, specialty_code=code,
                modes=modes, place_types=places,
            ))
    db.flush()
    set_provider_place_types(db, account_id, sorted({place for _, places in saved.values() for place in places}))


def provider_communes(db: Session, account_id: int) -> list[str]:
    return list(
        db.scalars(
            select(ProviderCommune.commune)
            .join(Commune, Commune.name == ProviderCommune.commune)
            .where(ProviderCommune.account_id == account_id)
            .order_by(Commune.position)
        )
    )


def provider_module(db: Session, account_id: int) -> str:
    """Module B si le prestataire propose au moins un service à visite."""
    module_b = db.scalar(
        select(Service.key)
        .join(ProviderService, ProviderService.service_key == Service.key)
        .where(ProviderService.account_id == account_id, Service.module == "B")
        .limit(1)
    )
    return "B" if module_b is not None else "A"


def is_verified(provider: ProviderProfile) -> bool:
    return provider.verified_at is not None


# --- Prestataire : inscription et profil -------------------------------------


def register_provider(
    db: Session,
    account_id: int,
    *,
    full_name,
    phone_number,
    services,
    communes,
    id_document_file_id=None,
    selfie_file_id=None,
    portfolio_file_ids=None,
    added_services_reviewed: bool = False,
) -> tuple[ProviderProfile, bool]:
    """Inscription, ou nouvelle inscription, d'un prestataire.

    - nouveau : `pending_verification`, invisible du matching jusqu'à la
      validation de l'admin ;
    - refusé qui se réinscrit : repasse `pending_verification` (nouvelle
      demande de vérification) ;
    - en attente ou vérifié : nom, numéro, services, communes et documents
      mis à jour, **statut inchangé**.

    Documents absents (None) : ceux déjà fournis sont gardés. Un vérifié
    n'ajoute pas de service ici (`service_needs_review`) : il envoie une
    demande. `added_services_reviewed` : seulement pour un outil d'admin qui
    reprend un état déjà validé par l'équipe (reprise SQLite), jamais pour un
    canal. Renvoie (profil, créé)."""
    account = _locked_account(db, account_id)
    full_name = _checked_name(full_name)
    phone_number = _checked_phone(phone_number)
    service_keys = _checked_provider_services(db, services, _current_services(db, account_id))
    commune_names = _checked_communes(db, communes)
    if id_document_file_id is not None:
        id_document_file_id = _checked_file_id(id_document_file_id)
    if selfie_file_id is not None:
        selfie_file_id = _checked_file_id(selfie_file_id)
    if portfolio_file_ids is not None:
        if not isinstance(portfolio_file_ids, (list, tuple)) or len(portfolio_file_ids) > MAX_PORTFOLIO_FILES:
            raise ProfileRefused("invalid_document", 400)
        portfolio_file_ids = [_checked_file_id(file_id) for file_id in portfolio_file_ids]

    provider = db.get(ProviderProfile, account_id, with_for_update=True)
    if provider is not None and not added_services_reviewed:
        _refuse_unreviewed_additions(provider, service_keys, _current_services(db, account_id))
    created = provider is None
    submitted = created or provider.status == "rejected"
    if created:
        provider = ProviderProfile(
            account_id=account_id,
            status="pending_verification",
            verified_at=None,
            is_suspended=False,
            suspended_at=None,
            badge="pending",
            average_rating=0.0,
            total_reviews=0,
            total_missions=0,
            success_rate=0.0,
            consecutive_ignored=0,
            portfolio_file_ids=[],
            created_at=_now(),
        )
        db.add(provider)
    elif provider.status == "rejected":
        provider.status = "pending_verification"
    provider.full_name = full_name
    if phone_number is not None:
        provider.phone_number = phone_number
    if id_document_file_id is not None:
        provider.id_document_file_id = id_document_file_id
    if selfie_file_id is not None:
        provider.selfie_file_id = selfie_file_id
    if portfolio_file_ids is not None:
        provider.portfolio_file_ids = portfolio_file_ids
    provider.updated_at = _now()
    _add_role(account, "provider")
    db.flush()
    _replace_services(db, account_id, service_keys)
    _replace_communes(db, account_id, commune_names)
    if created:
        # Sa photo de profil passe en revue : les clients d'un prestataire ne
        # voient qu'une photo comparée à sa pièce.
        _photos().provider_registered(db, account_id)
    if submitted:
        # Nouvelle demande de vérification : le dossier part aux admins avec
        # l'inscription, une fois.
        _events().provider_submitted(db, provider, provider.updated_at)
    return provider, created


def set_provider_services(db: Session, account_id: int, services) -> ProviderProfile:
    """Liste de services d'un prestataire. Vérifié : il ne peut que retirer
    (un ajout passe par `request_service_addition`). En attente de
    vérification : tout son profil sera revu, il modifie librement."""
    provider = _locked_provider(db, account_id)
    current = _current_services(db, account_id)
    keys = _checked_provider_services(db, services, current)
    _refuse_unreviewed_additions(provider, keys, current)
    _replace_services(db, account_id, keys)
    provider.updated_at = _now()
    db.flush()
    return provider


def _refuse_unreviewed_additions(provider: ProviderProfile, keys: list[str], current: list[str]) -> None:
    if is_verified(provider) and any(key not in current for key in keys):
        raise ProfileRefused("service_needs_review", 400)


# --- Prestataire : demandes d'ajout de service -------------------------------


def pending_addition_keys(db: Session, account_id: int) -> list[str]:
    return list(
        db.scalars(
            select(ProviderServiceAddition.service_key)
            .where(ProviderServiceAddition.account_id == account_id, ProviderServiceAddition.status == "pending")
            .order_by(ProviderServiceAddition.id)
        )
    )


def service_additions_of(db: Session, account_id: int, limit: int = 20) -> list[ProviderServiceAddition]:
    return list(
        db.scalars(
            select(ProviderServiceAddition)
            .where(ProviderServiceAddition.account_id == account_id)
            .order_by(ProviderServiceAddition.id.desc())
            .limit(max(1, min(limit, 50)))
        )
    )


def pending_service_additions(db: Session, limit: int = 10) -> list[ProviderServiceAddition]:
    """Plus anciennes d'abord : l'équipe les traite dans l'ordre d'arrivée."""
    return list(
        db.scalars(
            select(ProviderServiceAddition)
            .where(ProviderServiceAddition.status == "pending")
            .order_by(ProviderServiceAddition.id)
            .limit(max(1, min(limit, 50)))
        )
    )


def pending_service_addition_count(db: Session) -> int:
    return db.scalar(
        select(func.count()).select_from(ProviderServiceAddition).where(ProviderServiceAddition.status == "pending")
    ) or 0


def previous_rejection(db: Session, addition: ProviderServiceAddition) -> ProviderServiceAddition | None:
    """Dernier refus du même service pour ce prestataire, montré à l'admin."""
    return db.scalars(
        select(ProviderServiceAddition)
        .where(
            ProviderServiceAddition.account_id == addition.account_id,
            ProviderServiceAddition.service_key == addition.service_key,
            ProviderServiceAddition.status == "rejected",
            ProviderServiceAddition.id < addition.id,
        )
        .order_by(ProviderServiceAddition.id.desc())
        .limit(1)
    ).first()


def request_service_addition(
    db: Session, account_id: int, service_key, description="", photo_ids=None
) -> ProviderServiceAddition:
    """Demande d'un prestataire vérifié pour proposer un service de plus.

    Le verrou sur le profil sérialise les demandes d'une même personne : la
    limite (services actifs + demandes en attente) ne peut pas être dépassée
    par deux demandes simultanées. L'index unique partiel le garantit aussi
    pour un même service."""
    provider = _locked_provider(db, account_id)
    if not is_verified(provider):
        raise ProfileRefused("provider_not_verified")
    if not isinstance(service_key, str) or service_key not in {service.key for service in active_services(db)}:
        raise ProfileRefused("unknown_service", 400)
    if service_key in PROVIDER_EXCLUDED_SERVICES:
        raise ProfileRefused("service_not_for_providers", 400)
    current = _current_services(db, account_id)
    if service_key in current:
        raise ProfileRefused("service_already_offered")
    pending = pending_addition_keys(db, account_id)
    if service_key in pending:
        raise ProfileRefused("service_addition_pending")
    if len(current) + len(pending) >= MAX_PROVIDER_SERVICES:
        raise ProfileRefused("too_many_services", 400)
    if description is None:
        description = ""
    if not isinstance(description, str):
        raise ProfileRefused("invalid_description", 400)
    description = description.strip()
    if len(description) > MAX_ADDITION_DESCRIPTION_LENGTH:
        raise ProfileRefused("invalid_description", 400)

    addition = ProviderServiceAddition(
        account_id=account_id,
        service_key=service_key,
        description=description,
        status="pending",
        created_at=_now(),
    )
    db.add(addition)
    db.flush()
    try:
        fichiers.attach_to_addition(db, account_id, photo_ids if photo_ids is not None else [], addition.id)
    except fichiers.FileRefused as refusal:
        raise ProfileRefused(refusal.code, 400) from refusal
    return addition


def _locked_addition(db: Session, addition_id: int) -> ProviderServiceAddition:
    addition = db.get(ProviderServiceAddition, addition_id, with_for_update=True, populate_existing=True)
    if addition is None:
        raise ProfileRefused("service_addition_not_found", 404)
    return addition


def cancel_service_addition(db: Session, account_id: int, addition_id: int) -> ProviderServiceAddition:
    """Le prestataire retire sa propre demande en attente. Déjà retirée :
    rien ne change. Verrous dans l'ordre profil puis demande, comme partout."""
    _locked_provider(db, account_id)
    addition = _locked_addition(db, addition_id)
    if addition.account_id != account_id:
        # Jamais la demande de quelqu'un d'autre, sans dire qu'elle existe.
        raise ProfileRefused("service_addition_not_found", 404)
    if addition.status == "cancelled":
        return addition
    if addition.status != "pending":
        raise ProfileRefused("already_decided")
    addition.status = "cancelled"
    addition.decided_at = _now()
    db.flush()
    return addition


def decide_service_addition(
    db: Session, addition_id: int, approve: bool, admin_account_id: int | None, admin_note=None
) -> tuple[ProviderServiceAddition, bool]:
    """Décision de l'équipe, une seule fois. Approuver ajoute le service dans
    la même transaction ; la même décision répétée (double clic) ne refait
    rien et renvoie (demande, False). Renvoie (demande, décidée maintenant)."""
    found = db.get(ProviderServiceAddition, addition_id)
    if found is None:
        raise ProfileRefused("service_addition_not_found", 404)
    provider = _locked_provider(db, found.account_id)
    addition = _locked_addition(db, addition_id)
    target = "approved" if approve else "rejected"
    if addition.status == target:
        return addition, False
    if addition.status != "pending":
        raise ProfileRefused("already_decided")
    note = None
    if admin_note is not None:
        if not isinstance(admin_note, str):
            raise ProfileRefused("invalid_note", 400)
        note = admin_note.strip()[:MAX_ADMIN_NOTE_LENGTH] or None
    if approve:
        if addition.service_key not in {service.key for service in active_services(db)}:
            raise ProfileRefused("unknown_service", 400)
        current = _current_services(db, provider.account_id)
        if addition.service_key not in current:
            if len(current) >= MAX_PROVIDER_SERVICES:
                raise ProfileRefused("too_many_services")
            db.add(ProviderService(account_id=provider.account_id, service_key=addition.service_key))
        provider.updated_at = _now()
    addition.status = target
    addition.admin_note = note
    addition.decided_by_account_id = admin_account_id
    addition.decided_at = _now()
    db.flush()
    _events().service_addition_decided(db, addition)
    return addition, True


def set_provider_communes(db: Session, account_id: int, communes) -> ProviderProfile:
    provider = _locked_provider(db, account_id)
    _replace_communes(db, account_id, _checked_communes(db, communes))
    provider.updated_at = _now()
    db.flush()
    return provider


def _replace_services(db: Session, account_id: int, service_keys: list[str]) -> None:
    current = set(_current_services(db, account_id))
    removed = current - set(service_keys)
    if removed:
        db.query(ProviderSpecialty).filter(
            ProviderSpecialty.account_id == account_id, ProviderSpecialty.service_key.in_(removed),
        ).delete(synchronize_session=False)
        db.query(ProviderService).filter(
            ProviderService.account_id == account_id, ProviderService.service_key.in_(removed),
        ).delete(synchronize_session=False)
    db.add_all(ProviderService(account_id=account_id, service_key=key) for key in service_keys if key not in current)
    db.flush()


def _replace_communes(db: Session, account_id: int, commune_names: list[str]) -> None:
    db.query(ProviderCommune).filter(ProviderCommune.account_id == account_id).delete(synchronize_session=False)
    db.add_all(ProviderCommune(account_id=account_id, commune=name) for name in commune_names)
    db.flush()


# --- Prestataire : statuts ---------------------------------------------------


def set_own_availability(db: Session, account_id: int, status: str) -> ProviderProfile:
    """Le prestataire se met disponible ou hors ligne. Seulement s'il est
    vérifié et non suspendu. Quitter la pause (3 refus) remet le compteur de
    refus à zéro : sinon un seul refus de plus le remettrait en pause."""
    if status not in SELF_STATUSES:
        raise ProfileRefused("status_not_allowed", 400)
    provider = _locked_provider(db, account_id)
    if not is_verified(provider):
        raise ProfileRefused("provider_not_verified")
    if provider.is_suspended:
        raise ProfileRefused("provider_suspended")
    if provider.status == "paused":
        provider.consecutive_ignored = 0
    provider.status = status
    provider.updated_at = _now()
    db.flush()
    return provider


def verify_provider(db: Session, account_id: int) -> ProviderProfile:
    """Validation par l'admin : le prestataire devient vérifié et disponible.
    Déjà vérifié : rien ne change (même réponse). Refusé : il doit d'abord se
    réinscrire (nouvelle demande). Exige une identité acceptée par un
    vérificateur (pièce + vidéo dans l'app, décision de Ben du 25/12/2026) :
    sans elle, refus `identity_not_verified`, quel que soit le canal. Exige
    aussi la photo de profil acceptée, comparée à la pièce (décision de Ben
    du 27/12/2026, celle que voient ses clients) : `photo_not_verified`."""
    provider = _locked_provider(db, account_id)
    if is_verified(provider):
        return provider
    if provider.status != "pending_verification":
        raise ProfileRefused("provider_not_pending")
    if not _identite().personne_verifiee(db, account_id):
        raise ProfileRefused("identity_not_verified")
    if not _photos().photo_verifiee(db, account_id):
        raise ProfileRefused("photo_not_verified")
    provider.verified_at = _now()
    provider.status = "available"
    if provider.badge == "pending":
        provider.badge = "verified"
    provider.updated_at = _now()
    db.flush()
    _events().provider_decided(db, provider, "verify", provider.updated_at)
    return provider


def reject_provider(db: Session, account_id: int) -> ProviderProfile:
    """Refus par l'admin d'un prestataire en attente. Déjà refusé : rien ne
    change. Un prestataire vérifié ne se « refuse » pas : on le suspend."""
    provider = _locked_provider(db, account_id)
    if provider.status == "rejected":
        return provider
    if provider.status != "pending_verification":
        raise ProfileRefused("provider_not_pending")
    provider.status = "rejected"
    provider.updated_at = _now()
    db.flush()
    _events().provider_decided(db, provider, "reject", provider.updated_at)
    return provider


def set_suspended(db: Session, account_id: int, suspended: bool) -> ProviderProfile:
    """Suspension ou rétablissement par l'admin. Idempotent. Rétablir exige
    une identité acceptée : une identité retirée suspend le prestataire
    (identite.decide) et un simple rétablissement ne la contourne pas. La
    photo de profil acceptée aussi (elle prend fin avec l'identité)."""
    provider = _locked_provider(db, account_id)
    if provider.is_suspended and not suspended:
        if not _identite().personne_verifiee(db, account_id):
            raise ProfileRefused("identity_not_verified")
        if not _photos().photo_verifiee(db, account_id):
            raise ProfileRefused("photo_not_verified")
    if provider.is_suspended != suspended:
        provider.is_suspended = suspended
        provider.suspended_at = _now() if suspended else None
        provider.updated_at = _now()
        db.flush()
        _events().provider_decided(db, provider, "suspend" if suspended else "unsuspend", provider.updated_at)
    return provider


def record_declined_alert(db: Session, account_id: int) -> ProviderProfile:
    """Le prestataire refuse une mission dont il a été prévenu. Une seule
    instruction : deux refus simultanés comptent pour deux, et la mise en
    pause au 3e refus d'affilée ne peut pas être manquée."""
    _locked_provider(db, account_id)
    next_count = ProviderProfile.consecutive_ignored + 1
    db.execute(
        update(ProviderProfile)
        .where(ProviderProfile.account_id == account_id)
        .values(
            consecutive_ignored=next_count,
            status=case(
                (
                    (ProviderProfile.status == "available") & (next_count >= MAX_CONSECUTIVE_DECLINES),
                    "paused",
                ),
                else_=ProviderProfile.status,
            ),
            updated_at=_now(),
        )
        .execution_options(synchronize_session=False)
    )
    provider = db.get(ProviderProfile, account_id)
    db.refresh(provider)
    return provider


def reset_declined_alerts(db: Session, account_id: int) -> ProviderProfile:
    """Le prestataire a répondu à une mission (devis) : compteur à zéro."""
    provider = _locked_provider(db, account_id)
    if provider.consecutive_ignored:
        provider.consecutive_ignored = 0
        provider.updated_at = _now()
        db.flush()
    return provider


def admin_providers(db: Session, status: str | None = None, limit: int = 20) -> list[ProviderProfile]:
    """Prestataires pour l'écran admin : les plus anciens d'abord (une file
    de vérification se traite dans l'ordre d'arrivée)."""
    if status is not None and status not in PROVIDER_STATUSES:
        raise ProfileRefused("invalid_status", 400)
    query = select(ProviderProfile).order_by(ProviderProfile.created_at, ProviderProfile.account_id)
    if status is not None:
        query = query.where(ProviderProfile.status == status)
    return list(db.scalars(query.limit(max(1, min(limit, 50)))))


def admin_clients(db: Session, limit: int = 20) -> list[ClientProfile]:
    """Clients pour l'écran admin : les plus récents d'abord."""
    query = select(ClientProfile).order_by(ClientProfile.created_at.desc(), ClientProfile.account_id.desc())
    return list(db.scalars(query.limit(max(1, min(limit, 50)))))


def profile_counts(db: Session) -> dict:
    """Comptes affichés au tableau de bord admin."""
    return {
        "users": db.scalar(select(func.count()).select_from(ClientProfile)) or 0,
        "providers": db.scalar(select(func.count()).select_from(ProviderProfile)) or 0,
        "providers_pending": db.scalar(
            select(func.count()).select_from(ProviderProfile).where(ProviderProfile.status == "pending_verification")
        )
        or 0,
    }


# --- Matching ----------------------------------------------------------------


def matching_score(provider: ProviderProfile) -> float:
    score = BADGE_SCORES.get(provider.badge, 0)
    score += (provider.average_rating or 0.0) * 10
    score += min(provider.total_missions or 0, 50) * 0.2
    # Le bonus de fiabilité demande un minimum d'historique : sans lui, un
    # prestataire sans aucune mission partait à égalité avec un vétéran.
    if (provider.total_missions or 0) >= MIN_MISSIONS_FOR_SUCCESS_BONUS:
        if provider.success_rate == 100:
            score += 15
        elif provider.success_rate >= 90:
            score += 8
    return score


def can_quote_at_place(
    db: Session, account_id: int, place_type: str | None, *, lock: bool = False
) -> bool:
    """Le choix du lieu est vérifié à nouveau, même si une alerte a été reçue."""
    if place_type is None:
        # Une demande historique conserve les règles sous lesquelles elle est née.
        return True
    if place_type == PlaceType.INDUSTRIAL_SITE:
        # Les profils individuels ne portent aucune preuve d'entreprise.
        return False
    profile = db.get(ProviderProfile, account_id, with_for_update=lock, populate_existing=lock)
    return (
        profile is not None and profile.verified_at is not None and not profile.is_suspended
        and db.get(ProviderPlaceType, (account_id, place_type), populate_existing=lock) is not None
    )


def eligible_providers(
    db: Session, service: str, commune: str | None, *, exclude_account_id: int | None = None,
    place_type: PlaceType | None = None, specialty_code: str | None = None, mode: str | None = None,
) -> list[ProviderProfile]:
    """Prestataires à qui proposer une mission, du mieux classé au moins bien
    classé (à égalité, le plus ancien inscrit d'abord). Seuls ceux qui ont
    coché les versions en vigueur des conditions des prestataires sont
    proposés ; si aucune n'est publiée, personne ne l'est.

    Avec une spécialité : seuls ceux qui l'ont choisie, dans ce mode et, sur
    place, pour ce type de lieu. La commune ne compte que sur place : à
    distance, personne ne se déplace."""
    if (specialty_code is None) != (mode is None):
        raise ValueError("specialty_code et mode vont ensemble")
    remote = mode == REMOTE_MODE
    if place_type == PlaceType.INDUSTRIAL_SITE:
        return []
    try:
        terms_accepted = conditions.accepted_clauses(db, ProviderProfile.account_id, conditions.PROVIDER)
    except conditions.ConditionsError:
        logger.error("Conditions des prestataires non publiées : aucun prestataire proposé")
        return []
    query = (
        select(ProviderProfile)
        .join(ProviderService, ProviderService.account_id == ProviderProfile.account_id)
        .where(
            ProviderService.service_key == service,
            ProviderProfile.status == "available",
            ProviderProfile.verified_at.is_not(None),
            ProviderProfile.is_suspended.is_(False),
            *terms_accepted,
        )
        .order_by(ProviderProfile.created_at, ProviderProfile.account_id)
    )
    if not remote:
        query = query.join(
            ProviderCommune, ProviderCommune.account_id == ProviderProfile.account_id,
        ).where(ProviderCommune.commune == commune)
    if place_type is not None:
        query = query.join(
            ProviderPlaceType, ProviderPlaceType.account_id == ProviderProfile.account_id,
        ).where(ProviderPlaceType.place_type == place_type.value)
    if specialty_code is not None:
        query = query.add_columns(ProviderSpecialty.modes, ProviderSpecialty.place_types).join(
            ProviderSpecialty,
            (ProviderSpecialty.account_id == ProviderProfile.account_id)
            & (ProviderSpecialty.service_key == service),
        ).where(ProviderSpecialty.specialty_code == specialty_code)
    if exclude_account_id is not None:
        query = query.where(ProviderProfile.account_id != exclude_account_id)
    if specialty_code is None:
        providers = list(db.scalars(query))
    else:
        # Modes et types de lieu sont des listes JSON : comparées ici, pareil
        # sur Postgres et SQLite.
        providers = [
            provider for provider, modes, places in db.execute(query)
            if mode in (modes or []) and (remote or (place_type is not None and place_type.value in (places or [])))
        ]
    # Tri stable : l'ordre d'inscription départage les égalités.
    providers.sort(key=lambda provider: -matching_score(provider))
    return providers


def rank(db: Session, account_ids: list[int]) -> list[int]:
    """Classe des prestataires déjà choisis par l'appelant, au score seul.
    Les comptes sans profil prestataire sont omis ; à égalité, l'ordre reçu."""
    if not account_ids:
        return []
    providers = db.scalars(select(ProviderProfile).where(ProviderProfile.account_id.in_(account_ids))).all()
    position = {account_id: index for index, account_id in enumerate(account_ids)}
    ordered = sorted(providers, key=lambda provider: (-matching_score(provider), position[provider.account_id]))
    return [provider.account_id for provider in ordered]

