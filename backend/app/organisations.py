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
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import app_auth, identite, ledger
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

# Une invitation sans réponse s'éteint au bout de 14 jours : la personne
# invitée peut, entre-temps, faire vérifier son identité dans l'app.
INVITATION_TTL = timedelta(days=14)
# Invitations en attente au plus par entreprise : borne aussi la recherche de
# comptes par numéro qu'une invitation permet.
MAX_PENDING_INVITATIONS = 20
# Rôles où la personne doit avoir une identité acceptée pour être active
# (plan du 25/12) : le représentant agit au nom de l'entreprise, l'intervenant
# se rend chez les clients.
VERIFIED_ROLES = frozenset({REPRESENTATIVE, WORKER})
MAX_REASON_LENGTH = 200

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
    personne, qui ne l'est jamais une seconde fois (décision de Ben du
    27/11/2026) : une identité acceptée par le serveur d'identité. Un
    prestataire accepté l'est forcément aussi (`profils.verify_provider`
    l'exige depuis la PR 126) : son profil n'est pas relu ici."""
    return identite.personne_verifiee(db, account_id)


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
    representative_phone: str | None = None,
    now: datetime | None = None,
) -> Organization:
    """Crée une entreprise en brouillon et son compte. La personne qui la
    crée, déjà vérifiée, en est le représentant ; ou, avec
    `representative_phone`, une autre personne de NexisHub est invitée comme
    représentant et la personne qui crée devient responsable. Tout ou rien,
    dans la transaction de l'appelant (qui valide)."""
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

    creator = _person(db, creator_account_id, lock=True)
    if not person_verified(db, creator_account_id):
        raise OrganizationRefused("creator_not_verified", 403)
    representative = None
    if representative_phone is not None:
        representative = person_by_phone(db, representative_phone)
        if representative.id == creator.id:
            representative = None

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
                    role=REPRESENTATIVE if representative is None else MANAGER,
                    status="active",
                    invited_by_account_id=None,
                    invited_at=now,
                    responded_at=now,
                )
            )
            record_event(db, account.id, "created", actor_account_id=creator_account_id, now=now)
            if representative is not None:
                invitation = OrganizationMember(
                    organization_account_id=account.id,
                    person_account_id=representative.id,
                    role=REPRESENTATIVE,
                    status="invited",
                    invited_by_account_id=creator_account_id,
                    invited_at=now,
                )
                db.add(invitation)
                db.flush()
                record_event(
                    db, account.id, "member_invited", actor_account_id=creator_account_id, now=now,
                    member_id=invitation.id, role=REPRESENTATIVE,
                )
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


# --- Équipe (PR 2) -------------------------------------------------------------
# Chaque action verrouille l'entreprise, puis relit le lien de membre et le
# rôle de la personne qui agit, dans la transaction de l'action : un membre
# retiré pendant une action la voit refusée. L'appelant valide.


def person_by_phone(db: Session, phone: str) -> NexisAccount:
    """La personne de NexisHub dont le numéro de connexion, vérifié, est
    celui-ci."""
    try:
        normalized = app_auth.normalize_phone(phone)
    except app_auth.AuthError:
        raise OrganizationRefused("invalid_phone", 422) from None
    account = db.scalar(
        select(NexisAccount).where(
            NexisAccount.phone_e164 == normalized,
            NexisAccount.phone_verified_at.is_not(None),
            NexisAccount.kind == PERSON_KIND,
        )
    )
    if account is None:
        raise OrganizationRefused("person_not_found", 404)
    return account


def invitation_expired(member: OrganizationMember, now: datetime) -> bool:
    return member.status == "invited" and now >= member.invited_at + INVITATION_TTL


def _member_for_update(db: Session, organization_account_id: int, member_id: int) -> OrganizationMember:
    member = db.scalar(
        select(OrganizationMember)
        .where(OrganizationMember.id == member_id, OrganizationMember.organization_account_id == organization_account_id)
        .with_for_update()
    )
    if member is None:
        raise OrganizationRefused("member_not_found", 404)
    return member


def _end_invitation(db: Session, member: OrganizationMember, now: datetime, *, by: int | None, reason: str) -> None:
    member.status = "revoked"
    member.revoked_at = now
    member.revoked_by_account_id = by
    member.revoked_reason = reason


def _live_link(db: Session, organization_account_id: int, person_account_id: int) -> OrganizationMember | None:
    return db.scalar(
        select(OrganizationMember)
        .where(
            OrganizationMember.organization_account_id == organization_account_id,
            OrganizationMember.person_account_id == person_account_id,
            OrganizationMember.status.in_(("invited", "active")),
        )
        .with_for_update()
    )


def _require_unsuspended(organization: Organization) -> None:
    if organization.status == "suspended":
        raise OrganizationRefused("organization_suspended")


def _representative(db: Session, organization_account_id: int, status: str) -> OrganizationMember | None:
    return db.scalar(
        select(OrganizationMember).where(
            OrganizationMember.organization_account_id == organization_account_id,
            OrganizationMember.role == REPRESENTATIVE,
            OrganizationMember.status == status,
        )
    )


def invite_member(
    db: Session,
    organization_account_id: int,
    *,
    actor_account_id: int,
    phone: str,
    role: str,
    rights=None,
    now: datetime | None = None,
) -> OrganizationMember:
    """Invite une personne de NexisHub, par son numéro vérifié.

    Le représentant invite un responsable, un comptable ou un intervenant,
    avec des droits adaptés s'il le veut. Le représentant lui-même n'est
    invité que pour une entreprise encore en brouillon et sans représentant
    (le premier invité a refusé ou n'a pas répondu à temps), par la personne
    qui l'a créée : changer de représentant passe par l'équipe NexisHub."""
    now = now or _now()
    if role not in ORGANIZATION_ROLES:
        raise OrganizationRefused("invalid_role", 422)
    if role == REPRESENTATIVE:
        organization = organization_for_update(db, organization_account_id)
        member = active_member(db, organization_account_id, actor_account_id)
        if member is None or organization.created_by_account_id != actor_account_id:
            raise OrganizationRefused("organization_forbidden", 403)
        if organization.status != "draft" or _representative(db, organization_account_id, "active") is not None:
            raise OrganizationRefused("representative_already_set")
        pending = _representative(db, organization_account_id, "invited")
        if pending is not None:
            if not invitation_expired(pending, now):
                raise OrganizationRefused("representative_already_invited")
            _end_invitation(db, pending, now, by=None, reason="expired")
            db.flush()
        stored_rights = checked_rights(role, rights)
    else:
        require_right(db, organization_account_id, actor_account_id, MANAGE_MEMBERS)
        organization = organization_for_update(db, organization_account_id)
        stored_rights = checked_rights(role, rights)
    _require_unsuspended(organization)
    person = person_by_phone(db, phone)
    if person.id == actor_account_id:
        raise OrganizationRefused("cannot_invite_yourself", 422)
    existing = _live_link(db, organization_account_id, person.id)
    if existing is not None:
        if existing.status == "active":
            raise OrganizationRefused("already_member")
        if not invitation_expired(existing, now):
            raise OrganizationRefused("already_invited")
        _end_invitation(db, existing, now, by=None, reason="expired")
        db.flush()
    pending_count = db.scalar(
        select(func.count()).select_from(OrganizationMember).where(
            OrganizationMember.organization_account_id == organization_account_id,
            OrganizationMember.status == "invited",
        )
    )
    if pending_count >= MAX_PENDING_INVITATIONS:
        raise OrganizationRefused("too_many_invitations")
    invitation = OrganizationMember(
        organization_account_id=organization_account_id,
        person_account_id=person.id,
        role=role,
        status="invited",
        rights=stored_rights,
        invited_by_account_id=actor_account_id,
        invited_at=now,
    )
    db.add(invitation)
    db.flush()
    record_event(
        db, organization_account_id, "member_invited", actor_account_id=actor_account_id, now=now,
        member_id=invitation.id, role=role, rights=stored_rights,
    )
    organization.updated_at = now
    db.flush()
    return invitation


def respond_to_invitation(
    db: Session, organization_account_id: int, member_id: int, *, person_account_id: int, accept: bool,
    now: datetime | None = None,
) -> OrganizationMember:
    """La personne invitée accepte ou refuse. Accepter comme représentant ou
    intervenant demande une identité acceptée : sans elle, l'invitation
    reste en attente le temps de la faire vérifier dans l'app."""
    now = now or _now()
    organization = organization_for_update(db, organization_account_id)
    member = _member_for_update(db, organization_account_id, member_id)
    if member.person_account_id != person_account_id:
        # Ne dit pas à quelqu'un d'autre qu'une invitation existe.
        raise OrganizationRefused("member_not_found", 404)
    if member.status != "invited":
        raise OrganizationRefused("invitation_not_pending")
    if invitation_expired(member, now):
        raise OrganizationRefused("invitation_expired")
    if organization.status not in ACTIVE_ORGANIZATION_STATUSES:
        raise OrganizationRefused("organization_closed")
    if accept:
        _require_unsuspended(organization)
        if member.role in VERIFIED_ROLES and not person_verified(db, person_account_id):
            raise OrganizationRefused("identity_not_verified", 403)
        if member.role == REPRESENTATIVE and organization.status != "draft":
            raise OrganizationRefused("representative_already_set")
    member.status = "active" if accept else "declined"
    member.responded_at = now
    record_event(
        db, organization_account_id, "invitation_accepted" if accept else "invitation_declined",
        actor_account_id=person_account_id, now=now, member_id=member.id, role=member.role,
    )
    organization.updated_at = now
    db.flush()
    return member


def remove_member(
    db: Session, organization_account_id: int, member_id: int, *, actor_account_id: int, reason: str | None = None,
    now: datetime | None = None,
) -> OrganizationMember:
    """Le représentant retire un membre ou annule une invitation. Le
    représentant ne se retire pas : un changement de représentant passe par
    l'équipe NexisHub. Possible même pour une entreprise suspendue : c'est
    un geste de protection."""
    now = now or _now()
    require_right(db, organization_account_id, actor_account_id, MANAGE_MEMBERS)
    member = _member_for_update(db, organization_account_id, member_id)
    if member.role == REPRESENTATIVE and member.status == "active":
        raise OrganizationRefused("representative_not_removable")
    if member.status not in ("invited", "active"):
        raise OrganizationRefused("member_not_live")
    cleaned = _clean_reason(reason) or ("invitation_cancelled" if member.status == "invited" else "removed")
    previous = member.status
    _end_invitation(db, member, now, by=actor_account_id, reason=cleaned)
    record_event(
        db, organization_account_id, "member_removed", actor_account_id=actor_account_id, now=now,
        member_id=member.id, role=member.role, previous_status=previous,
    )
    db.flush()
    return member


def leave_organization(
    db: Session, organization_account_id: int, *, person_account_id: int, now: datetime | None = None
) -> OrganizationMember:
    """Une personne quitte une entreprise. Pas le représentant."""
    now = now or _now()
    organization_for_update(db, organization_account_id)
    member = _live_link(db, organization_account_id, person_account_id)
    if member is None or member.status != "active":
        raise OrganizationRefused("organization_forbidden", 403)
    if member.role == REPRESENTATIVE:
        raise OrganizationRefused("representative_not_removable")
    _end_invitation(db, member, now, by=person_account_id, reason="left")
    record_event(
        db, organization_account_id, "member_left", actor_account_id=person_account_id, now=now,
        member_id=member.id, role=member.role,
    )
    db.flush()
    return member


def change_member(
    db: Session, organization_account_id: int, member_id: int, *, actor_account_id: int, role: str, rights=None,
    now: datetime | None = None,
) -> OrganizationMember:
    """Le représentant change le rôle et les droits d'un membre ou d'une
    invitation (tout est remplacé : `rights` vide, ceux du rôle). Jamais le
    rôle de représentant, ni vers lui."""
    now = now or _now()
    require_right(db, organization_account_id, actor_account_id, MANAGE_MEMBERS)
    organization = organization_for_update(db, organization_account_id)
    _require_unsuspended(organization)
    member = _member_for_update(db, organization_account_id, member_id)
    if member.status not in ("invited", "active"):
        raise OrganizationRefused("member_not_live")
    if member.role == REPRESENTATIVE or role == REPRESENTATIVE:
        raise OrganizationRefused("representative_role_fixed")
    if role not in INVITABLE_ROLES:
        raise OrganizationRefused("invalid_role", 422)
    stored_rights = checked_rights(role, rights)
    if member.status == "active" and role in VERIFIED_ROLES and not person_verified(db, member.person_account_id):
        raise OrganizationRefused("identity_not_verified", 403)
    if member.role == role and member.rights == stored_rights:
        return member
    previous_role, previous_rights = member.role, member.rights
    member.role = role
    member.rights = stored_rights
    record_event(
        db, organization_account_id, "member_changed", actor_account_id=actor_account_id, now=now,
        member_id=member.id, role=role, rights=stored_rights, previous_role=previous_role,
        previous_rights=previous_rights,
    )
    organization.updated_at = now
    db.flush()
    return member


def _clean_reason(reason) -> str | None:
    if reason is None:
        return None
    if not isinstance(reason, str):
        raise OrganizationRefused("invalid_reason", 422)
    cleaned = " ".join(reason.split())
    if len(cleaned) > MAX_REASON_LENGTH:
        raise OrganizationRefused("invalid_reason", 422)
    return cleaned or None


# --- Lectures ------------------------------------------------------------------


def memberships(db: Session, person_account_id: int, now: datetime | None = None) -> list[OrganizationMember]:
    """Liens vivants d'une personne : entreprises où elle est active, et
    invitations qui attendent sa réponse (pas les invitations éteintes)."""
    now = now or _now()
    rows = db.scalars(
        select(OrganizationMember)
        .where(
            OrganizationMember.person_account_id == person_account_id,
            OrganizationMember.status.in_(("invited", "active")),
        )
        .order_by(OrganizationMember.id)
    ).all()
    return [row for row in rows if not invitation_expired(row, now)]


def readable_member(db: Session, organization_account_id: int, person_account_id: int) -> OrganizationMember:
    """Membre actif d'une entreprise qu'il peut encore lire (ni refusée ni
    fermée) ; sinon le même refus, qu'elle existe ou non."""
    member = active_member(db, organization_account_id, person_account_id)
    organization = db.get(Organization, organization_account_id)
    if member is None or organization is None or organization.status not in ACTIVE_ORGANIZATION_STATUSES:
        raise OrganizationRefused("organization_forbidden", 403)
    return member


def team(db: Session, organization_account_id: int, now: datetime | None = None) -> list[OrganizationMember]:
    """Membres actifs et invitations encore valables."""
    now = now or _now()
    rows = db.scalars(
        select(OrganizationMember)
        .where(
            OrganizationMember.organization_account_id == organization_account_id,
            OrganizationMember.status.in_(("invited", "active")),
        )
        .order_by(OrganizationMember.id)
    ).all()
    return [row for row in rows if not invitation_expired(row, now)]


def balances(db: Session, organization_account_id: int) -> dict:
    """Solde du portefeuille de l'entreprise, par monnaie (grand livre)."""
    return ledger.wallet_balances(db, organization_account_id)
