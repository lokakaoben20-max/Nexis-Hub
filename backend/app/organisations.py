"""Comptes entreprises : la seule source des règles d'une entreprise.

Une entreprise est un compte `accounts` de type `organization`, avec son
propre portefeuille dans le grand livre (rien ne change dans ledger.py : seul
le titulaire du portefeuille change). Elle ne se connecte jamais : ce sont
ses membres, des personnes, qui agissent pour elle, chacun avec un rôle et
des droits. Conception du 27/11/2026, décisions de Ben du 27 et du 28/11 :

- quatre rôles : représentant, responsable (`manager`), comptable,
  intervenant (`worker`) ; un seul représentant actif ;
- le représentant peut adapter, pour chaque personne, les droits de voir les
  missions, le solde, l'équipe et d'affecter les missions ; inviter ou
  retirer quelqu'un, gérer les numéros de retrait et retirer restent à lui
  seul ;
- une personne déjà vérifiée ne l'est jamais une seconde fois : la
  vérification d'une personne est lue à un seul endroit, `person_verified` ;
- le nom est protégé : forme normalisée unique, noms réservés à NexisHub
  refusés, RCCM, IDNAT et NIF uniques ; le nom devient définitif quand
  l'équipe valide le RCCM.

Les apps et les canaux ne font qu'afficher ce que ce module autorise.
Chaque refus porte un code stable (`OrganizationRefused.code`)."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import identite
from backend.app.models import (
    ORGANIZATION_ACTIVITIES,
    ORGANIZATION_KIND,
    ORGANIZATION_LEGAL_FORMS,
    ORGANIZATION_ROLES,
    PERSON_KIND,
    Commune,
    NexisAccount,
    Organization,
    OrganizationEvent,
    OrganizationMember,
    ProviderProfile,
)

# --- Droits -----------------------------------------------------------------

SEE_MISSIONS = "see_missions"
SEE_BALANCE = "see_balance"
SEE_TEAM = "see_team"
ASSIGN_MISSIONS = "assign_missions"
MANAGE_MEMBERS = "manage_members"
MANAGE_NUMBERS = "manage_numbers"
WITHDRAW = "withdraw"

RIGHTS = (SEE_MISSIONS, SEE_BALANCE, SEE_TEAM, ASSIGN_MISSIONS, MANAGE_MEMBERS, MANAGE_NUMBERS, WITHDRAW)
# Ce que le représentant peut adapter pour chaque personne. Les autres droits
# suivent le rôle, sans exception.
EDITABLE_RIGHTS = frozenset({SEE_MISSIONS, SEE_BALANCE, SEE_TEAM, ASSIGN_MISSIONS})
# Droits réservés au représentant, jamais donnés à un autre rôle.
REPRESENTATIVE_ONLY_RIGHTS = frozenset({MANAGE_MEMBERS, MANAGE_NUMBERS, WITHDRAW})

REPRESENTATIVE = "representative"
MANAGER = "manager"
ACCOUNTANT = "accountant"
WORKER = "worker"
INVITABLE_ROLES = (MANAGER, ACCOUNTANT, WORKER)

ROLE_DEFAULT_RIGHTS: dict[str, frozenset[str]] = {
    REPRESENTATIVE: frozenset(RIGHTS),
    MANAGER: frozenset({SEE_MISSIONS, SEE_BALANCE, SEE_TEAM, ASSIGN_MISSIONS}),
    ACCOUNTANT: frozenset({SEE_MISSIONS, SEE_BALANCE, SEE_TEAM}),
    WORKER: frozenset(),
}
assert set(ROLE_DEFAULT_RIGHTS) == set(ORGANIZATION_ROLES)

# Ce qu'une entreprise doit être pour qu'on y agisse : une entreprise refusée
# ou fermée n'accepte plus rien.
ACTIVE_ORGANIZATION_STATUSES = frozenset(
    {"draft", "pending_verification", "correction_requested", "verified", "suspended"}
)

MAX_NAME_LENGTH = 200
MAX_LEGAL_NUMBER_LENGTH = 64
MAX_EMAIL_LENGTH = 254


class OrganizationRefused(ValueError):
    """Refus métier sur une entreprise : code stable pour le canal."""

    def __init__(self, code: str, http_status: int = 409):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def effective_rights(member: OrganizationMember) -> frozenset[str]:
    """Droits réels d'un membre actif : ceux de son rôle, ou ceux que le
    représentant a choisis pour lui parmi `EDITABLE_RIGHTS`. Les droits
    réservés au représentant ne s'adaptent jamais. Un membre qui n'est pas
    actif n'a aucun droit."""
    if member.status != "active":
        return frozenset()
    base = ROLE_DEFAULT_RIGHTS[member.role]
    if member.role == REPRESENTATIVE or member.rights is None:
        return base
    chosen = frozenset(member.rights) & EDITABLE_RIGHTS
    return chosen | (base - EDITABLE_RIGHTS)


def checked_rights(role: str, rights) -> list[str] | None:
    """Droits adaptés pour un rôle, tels qu'ils seront gardés ; refuse un
    droit inconnu, un droit qui ne s'adapte pas, ou toute adaptation pour le
    représentant."""
    if rights is None:
        return None
    if role == REPRESENTATIVE:
        raise OrganizationRefused("representative_rights_fixed", 422)
    values = list(dict.fromkeys(rights))
    for right in values:
        if right not in RIGHTS:
            raise OrganizationRefused("unknown_right", 422)
        if right not in EDITABLE_RIGHTS:
            raise OrganizationRefused("right_not_editable", 422)
    return sorted(values)


# --- Nom et numéros légaux ---------------------------------------------------

# Mots de la forme juridique, retirés du nom avant la comparaison :
# « Kasa Services SARLU » et « KASA services » sont le même nom.
_LEGAL_FORM_WORDS = frozenset({"sarl", "sarlu", "sa", "sas", "sasu", "ets", "etablissement", "etablissements", "ste", "societe"})
# Aucun nom d'entreprise ne peut contenir le nom de NexisHub (forme compacte,
# sans espaces) : « Nexis Hub Services », « NEXIS-HUB », « Nexis » sont refusés.
RESERVED_NAME_FRAGMENTS = ("nexis",)


def _ascii_words(value: str) -> list[str]:
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.findall(r"[a-z0-9]+", without_accents.casefold())


def name_key(legal_name: str) -> str:
    """Forme d'un nom qui sert à l'unicité : minuscules, sans accents ni
    ponctuation, sans les mots de la forme juridique, mots séparés d'une
    espace. Vide si rien ne reste."""
    words = [word for word in _ascii_words(legal_name) if word not in _LEGAL_FORM_WORDS]
    return " ".join(words)


def is_reserved_name(key: str) -> bool:
    compact = key.replace(" ", "")
    return any(fragment in compact for fragment in RESERVED_NAME_FRAGMENTS)


def legal_number_key(value: str) -> str:
    """Forme d'un RCCM, IDNAT ou NIF qui sert à l'unicité : lettres et
    chiffres seulement, en majuscules (« CD/KNG/RCCM/24-B-01234 » et
    « cd kng rccm 24 b 01234 » sont le même numéro)."""
    return "".join(_ascii_words(value)).upper()


def _clean_text(value, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise OrganizationRefused(f"invalid_{field}", 422)
    cleaned = " ".join(value.split())
    if not cleaned:
        raise OrganizationRefused(f"missing_{field}", 422)
    if len(cleaned) > max_length:
        raise OrganizationRefused(f"invalid_{field}", 422)
    return cleaned


def _checked_email(email) -> str | None:
    if email is None:
        return None
    value = _clean_text(email, "email", MAX_EMAIL_LENGTH)
    local, at, domain = value.partition("@")
    if not at or not local or " " in value or "@" in domain or "." not in domain.strip("."):
        raise OrganizationRefused("invalid_email", 422)
    if domain.startswith(".") or domain.endswith("."):
        raise OrganizationRefused("invalid_email", 422)
    return value


# --- Personnes ---------------------------------------------------------------


def person_verified(db: Session, account_id: int) -> bool:
    """La personne a-t-elle déjà été vérifiée par l'équipe (pièce et visage) ?

    Seul endroit où les comptes entreprises lisent la vérification d'une
    personne. Une personne vérifiée ne l'est jamais une seconde fois
    (décision de Ben du 27/11/2026) : c'est vrai d'une identité acceptée par
    le serveur d'identité (`identite.personne_verifiee`), et d'un prestataire
    déjà accepté par l'équipe sur sa pièce et son visage, non suspendu."""
    if identite.personne_verifiee(db, account_id):
        return True
    profile = db.get(ProviderProfile, account_id)
    return profile is not None and profile.verified_at is not None and not profile.is_suspended


def _person(db: Session, account_id: int, *, lock: bool = False) -> NexisAccount:
    query = select(NexisAccount).where(NexisAccount.id == account_id)
    if lock:
        query = query.with_for_update()
    account = db.scalar(query)
    if account is None or account.kind != PERSON_KIND:
        raise OrganizationRefused("person_not_found", 404)
    return account


# --- Entreprise et membres ---------------------------------------------------


def record_event(
    db: Session, organization_account_id: int, kind: str, *, actor_account_id: int | None, now: datetime, **details
) -> OrganizationEvent:
    """Écrit une ligne du journal dans la transaction en cours."""
    event = OrganizationEvent(
        organization_account_id=organization_account_id,
        actor_account_id=actor_account_id,
        kind=kind,
        details=details,
        created_at=now,
    )
    db.add(event)
    return event


def organization_for_update(db: Session, organization_account_id: int) -> Organization:
    """L'entreprise, verrouillée jusqu'à la fin de la transaction : toutes
    les écritures d'une même entreprise passent l'une après l'autre."""
    organization = db.scalar(
        select(Organization).where(Organization.account_id == organization_account_id).with_for_update()
    )
    if organization is None:
        raise OrganizationRefused("organization_not_found", 404)
    return organization


def active_member(db: Session, organization_account_id: int, person_account_id: int) -> OrganizationMember | None:
    return db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_account_id == organization_account_id,
            OrganizationMember.person_account_id == person_account_id,
            OrganizationMember.status == "active",
        )
    )


def require_right(db: Session, organization_account_id: int, person_account_id: int, right: str) -> OrganizationMember:
    """Membre actif qui a ce droit, relu après le verrou de l'entreprise :
    un membre retiré, ou dont le droit a été retiré, entre le début d'une
    action et son écriture voit l'action refusée. Sans le droit, le refus ne
    dit pas si la personne est membre."""
    if right not in RIGHTS:
        raise ValueError(f"droit inconnu : {right}")
    organization = organization_for_update(db, organization_account_id)
    member = active_member(db, organization_account_id, person_account_id)
    if member is None or right not in effective_rights(member):
        raise OrganizationRefused("organization_forbidden", 403)
    if organization.status not in ACTIVE_ORGANIZATION_STATUSES:
        raise OrganizationRefused("organization_closed")
    return member


def create_organization(
    db: Session,
    *,
    creator_account_id: int,
    legal_name: str,
    legal_form: str,
    activity: str,
    rccm: str,
    idnat: str,
    nif: str,
    commune: str,
    email: str | None = None,
    now: datetime | None = None,
) -> Organization:
    """Crée une entreprise en brouillon, son compte et son représentant : la
    personne qui la crée, déjà vérifiée. Tout ou rien, dans la transaction de
    l'appelant (qui valide)."""
    now = now or _now()
    if legal_form not in ORGANIZATION_LEGAL_FORMS:
        raise OrganizationRefused("invalid_legal_form", 422)
    if activity not in ORGANIZATION_ACTIVITIES:
        raise OrganizationRefused("invalid_activity", 422)
    legal_name = _clean_text(legal_name, "name", MAX_NAME_LENGTH)
    key = name_key(legal_name)
    if not key:
        raise OrganizationRefused("invalid_name", 422)
    if is_reserved_name(key):
        raise OrganizationRefused("name_reserved", 422)
    numbers = {}
    for field, value in (("rccm", rccm), ("idnat", idnat), ("nif", nif)):
        cleaned = _clean_text(value, field, MAX_LEGAL_NUMBER_LENGTH)
        number_key = legal_number_key(cleaned)
        if not number_key:
            raise OrganizationRefused(f"invalid_{field}", 422)
        numbers[field] = (cleaned, number_key)
    email = _checked_email(email)
    if db.get(Commune, commune) is None:
        raise OrganizationRefused("unknown_commune", 422)

    _person(db, creator_account_id, lock=True)
    if not person_verified(db, creator_account_id):
        raise OrganizationRefused("representative_not_verified", 403)

    taken = _taken_field(db, key, {field: number_key for field, (_, number_key) in numbers.items()})
    if taken is not None:
        raise OrganizationRefused(taken)

    try:
        with db.begin_nested():
            account = NexisAccount(kind=ORGANIZATION_KIND)
            db.add(account)
            db.flush()
            organization = Organization(
                account_id=account.id,
                legal_name=legal_name,
                name_key=key,
                legal_form=legal_form,
                activity=activity,
                rccm=numbers["rccm"][0],
                rccm_key=numbers["rccm"][1],
                idnat=numbers["idnat"][0],
                idnat_key=numbers["idnat"][1],
                nif=numbers["nif"][0],
                nif_key=numbers["nif"][1],
                commune=commune,
                email=email,
                status="draft",
                created_by_account_id=creator_account_id,
                created_at=now,
                updated_at=now,
            )
            db.add(organization)
            db.flush()
            db.add(
                OrganizationMember(
                    organization_account_id=account.id,
                    person_account_id=creator_account_id,
                    role=REPRESENTATIVE,
                    status="active",
                    invited_by_account_id=None,
                    invited_at=now,
                    responded_at=now,
                )
            )
            record_event(db, account.id, "created", actor_account_id=creator_account_id, now=now)
            db.flush()
    except IntegrityError:
        # Une autre demande a pris le même nom ou le même numéro au même
        # instant : l'index unique a tranché, on dit lequel.
        taken = _taken_field(db, key, {field: number_key for field, (_, number_key) in numbers.items()})
        raise OrganizationRefused(taken or "organization_conflict") from None
    return organization


def _taken_field(db: Session, key: str, number_keys: dict[str, str]) -> str | None:
    """Premier nom ou numéro déjà pris par une entreprise ni refusée ni
    fermée, sous la forme d'un code de refus."""
    alive = Organization.status.not_in(("rejected", "closed"))
    if db.scalar(select(Organization.account_id).where(Organization.name_key == key, alive).limit(1)) is not None:
        return "name_taken"
    columns = {"rccm": Organization.rccm_key, "idnat": Organization.idnat_key, "nif": Organization.nif_key}
    for field, number_key in number_keys.items():
        if db.scalar(select(Organization.account_id).where(columns[field] == number_key, alive).limit(1)) is not None:
            return f"{field}_taken"
    return None
