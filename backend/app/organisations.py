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

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import app_auth, conditions, fichiers, identite, identite_formats, ledger
from backend.app.models import (
    ORGANIZATION_ACTIVITIES,
    ORGANIZATION_DECISION_REASONS,
    ORGANIZATION_DOCUMENT_PURPOSE,
    ORGANIZATION_KIND,
    ORGANIZATION_LEGAL_FORMS,
    ORGANIZATION_ROLES,
    PERSON_KIND,
    Commune,
    NexisAccount,
    Organization,
    OrganizationEvent,
    OrganizationFileRead,
    OrganizationMember,
    OrganizationSubmission,
    OrganizationSubmissionFile,
    StoredFile,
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


# --- Dossier : documents légaux et décision de l'équipe (PR 3) ------------------
# Le représentant envoie, dans l'app, une photo du RCCM, de l'IDNAT et du NIF,
# et son pouvoir s'il n'est pas le gérant inscrit au RCCM ; il accepte, au nom
# de l'entreprise, les conditions des entreprises. L'équipe ouvre chaque
# document dans la console (ouverture inscrite au journal) et décide :
# vérifiée (nom définitif), correction demandée (nouveau dossier ensuite) ou
# refusée (le nom et les numéros sont libérés). Les documents d'une entreprise
# ne contiennent pas de pièce d'identité : ils vont dans le coffre général,
# lus par les admins de la console seulement.

DOCUMENT_KINDS = ("rccm", "idnat", "nif", "mandate")
REQUIRED_DOCUMENT_KINDS = ("rccm", "idnat", "nif")
MANDATE = "mandate"
# Un dossier ne s'envoie que depuis ces statuts.
SUBMITTABLE_STATUSES = frozenset({"draft", "correction_requested"})
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
# Un document envoyé doit être joint à un dossier dans les 24 heures ; sinon
# il est effacé (`purge_documents`).
UNATTACHED_DOCUMENT_TTL = timedelta(hours=24)
MAX_DOCUMENTS_PER_DAY = 30
MAX_SUBMISSIONS_PER_DAY = 5
MAX_DECISION_MESSAGE = 500
DECISION_ACTIONS = {"approve": "approved", "request_correction": "correction_requested", "reject": "rejected"}
# Contrôles cochés par l'équipe avant d'accepter ; le pouvoir seulement s'il
# y en a un.
APPROVAL_CHECKS = ("documents_readable", "name_matches", "numbers_match")
MANDATE_CHECK = "mandate_valid"



def _acting_representative(db: Session, organization_account_id: int, person_account_id: int) -> tuple[Organization, OrganizationMember]:
    """L'entreprise, verrouillée, et le représentant actif qui agit pour
    elle. Le dossier est l'affaire du représentant seul : sinon le même refus,
    que la personne soit membre ou non."""
    organization = organization_for_update(db, organization_account_id)
    member = active_member(db, organization_account_id, person_account_id)
    if member is None or member.role != REPRESENTATIVE:
        raise OrganizationRefused("organization_forbidden", 403)
    if organization.status not in ACTIVE_ORGANIZATION_STATUSES:
        raise OrganizationRefused("organization_closed")
    return organization, member


def _require_submittable(organization: Organization) -> None:
    if organization.status not in SUBMITTABLE_STATUSES:
        raise OrganizationRefused("dossier_not_editable")


def store_document(
    db: Session,
    organization_account_id: int,
    *,
    actor_account_id: int,
    data: bytes,
    now: datetime | None = None,
) -> StoredFile:
    """Contrôle, nettoie (JPEG réencodé, sans métadonnées), chiffre et écrit
    la photo d'un document de l'entreprise. Le fichier appartient à
    l'entreprise et n'est encore joint à aucun dossier. L'appelant valide."""
    now = now or _now()
    organization, _ = _acting_representative(db, organization_account_id, actor_account_id)
    _require_submittable(organization)
    if not data:
        raise OrganizationRefused("empty_file", 400)
    if len(data) > MAX_DOCUMENT_BYTES:
        raise OrganizationRefused("file_too_large", 413)
    recent = db.scalar(
        select(func.count())
        .select_from(StoredFile)
        .where(
            StoredFile.owner_account_id == organization_account_id,
            StoredFile.purpose == ORGANIZATION_DOCUMENT_PURPOSE,
            StoredFile.created_at >= now - timedelta(days=1),
        )
    ) or 0
    if recent >= MAX_DOCUMENTS_PER_DAY:
        raise OrganizationRefused("too_many_files", 429)
    try:
        cleaned = identite_formats.clean_jpeg(data)
    except identite_formats.FormatRefused as refusal:
        raise OrganizationRefused(refusal.code, 415 if refusal.code == "unsupported_file_type" else 422) from refusal
    stored = fichiers.write_new(db, organization_account_id, ORGANIZATION_DOCUMENT_PURPOSE, "image/jpeg", cleaned)
    record_event(db, organization_account_id, "document_uploaded", actor_account_id=actor_account_id, now=now, file_id=stored.id)
    db.flush()
    return stored


EDITABLE_DETAILS = ("legal_name", "legal_form", "activity", "rccm", "idnat", "nif", "commune", "email")


def update_details(
    db: Session,
    organization_account_id: int,
    *,
    actor_account_id: int,
    changes: dict,
    now: datetime | None = None,
) -> Organization:
    """Corrige les informations de l'entreprise avant l'envoi du dossier, ou
    après une demande de correction : mêmes contrôles qu'à la création (nom
    normalisé et numéros uniques, noms réservés). Le nom devient définitif à
    la vérification : ensuite, plus rien ne change ici. L'appelant valide."""
    now = now or _now()
    if not isinstance(changes, dict) or not changes or not set(changes) <= set(EDITABLE_DETAILS):
        raise OrganizationRefused("invalid_request", 422)
    organization, _ = _acting_representative(db, organization_account_id, actor_account_id)
    _require_submittable(organization)
    if organization.name_locked_at is not None:
        raise OrganizationRefused("name_locked")
    updates: dict = {}
    if "legal_name" in changes:
        legal_name = _clean_text(changes["legal_name"], "name", MAX_NAME_LENGTH)
        key = name_key(legal_name)
        if not key:
            raise OrganizationRefused("invalid_name", 422)
        if is_reserved_name(key):
            raise OrganizationRefused("name_reserved", 422)
        updates.update(legal_name=legal_name, name_key=key)
    if "legal_form" in changes:
        if changes["legal_form"] not in ORGANIZATION_LEGAL_FORMS:
            raise OrganizationRefused("invalid_legal_form", 422)
        updates["legal_form"] = changes["legal_form"]
    if "activity" in changes:
        if changes["activity"] not in ORGANIZATION_ACTIVITIES:
            raise OrganizationRefused("invalid_activity", 422)
        updates["activity"] = changes["activity"]
    number_keys: dict[str, str] = {}
    for field in ("rccm", "idnat", "nif"):
        if field in changes:
            cleaned = _clean_text(changes[field], field, MAX_LEGAL_NUMBER_LENGTH)
            number_key = legal_number_key(cleaned)
            if not number_key:
                raise OrganizationRefused(f"invalid_{field}", 422)
            updates[field], updates[f"{field}_key"] = cleaned, number_key
            number_keys[field] = number_key
    if "commune" in changes:
        if not isinstance(changes["commune"], str) or db.get(Commune, changes["commune"]) is None:
            raise OrganizationRefused("unknown_commune", 422)
        updates["commune"] = changes["commune"]
    if "email" in changes:
        updates["email"] = _checked_email(changes["email"])
    updates = {field: value for field, value in updates.items() if getattr(organization, field) != value}
    if not updates:
        return organization
    taken = _taken_field_except(
        db, organization_account_id, updates.get("name_key"),
        {field: key for field, key in number_keys.items() if f"{field}_key" in updates},
    )
    if taken is not None:
        raise OrganizationRefused(taken)
    try:
        with db.begin_nested():
            for field, value in updates.items():
                setattr(organization, field, value)
            organization.updated_at = now
            db.flush()
    except IntegrityError:
        raise OrganizationRefused("organization_conflict") from None
    record_event(
        db, organization_account_id, "details_changed", actor_account_id=actor_account_id, now=now,
        fields=sorted(field for field in updates if not field.endswith("_key")),
    )
    db.flush()
    return organization


def _taken_field_except(db: Session, organization_account_id: int, key: str | None, number_keys: dict[str, str]) -> str | None:
    """Comme `_taken_field`, sans compter l'entreprise elle-même."""
    alive = Organization.status.not_in(("rejected", "closed"))
    other = Organization.account_id != organization_account_id
    if key is not None and db.scalar(
        select(Organization.account_id).where(Organization.name_key == key, alive, other).limit(1)
    ) is not None:
        return "name_taken"
    columns = {"rccm": Organization.rccm_key, "idnat": Organization.idnat_key, "nif": Organization.nif_key}
    for field, number_key in number_keys.items():
        if db.scalar(select(Organization.account_id).where(columns[field] == number_key, alive, other).limit(1)) is not None:
            return f"{field}_taken"
    return None


def _unattached_document(db: Session, organization_account_id: int, file_id, now: datetime) -> StoredFile:
    if not isinstance(file_id, str) or len(file_id) != 32:
        raise OrganizationRefused("invalid_files", 422)
    row = db.get(StoredFile, file_id, with_for_update=True)
    attached = db.scalar(select(exists().where(OrganizationSubmissionFile.file_id == file_id)))
    if (
        row is None
        or row.owner_account_id != organization_account_id
        or row.purpose != ORGANIZATION_DOCUMENT_PURPOSE
        or row.deleted_at is not None
        or attached
        or row.created_at < now - UNATTACHED_DOCUMENT_TTL
    ):
        raise OrganizationRefused("invalid_files", 422)
    return row


def submit_dossier(
    db: Session,
    organization_account_id: int,
    *,
    actor_account_id: int,
    documents: dict,
    representative_is_manager: bool,
    terms=None,
    channel: str = "app",
    language: str = "fr",
    now: datetime | None = None,
) -> OrganizationSubmission:
    """Envoie le dossier à l'équipe (sans valider) : les trois documents, le
    pouvoir si le représentant n'est pas le gérant inscrit au RCCM, et les
    conditions des entreprises acceptées au nom de l'entreprise (dans cette
    même transaction, `terms`, ou déjà acceptées). L'entreprise passe « en
    vérification ».

    `documents` : {"rccm": id, "idnat": id, "nif": id, ["mandate": id]}.
    `terms` : None ou {"surface", "documents": [{"document_key", "version"}]}."""
    now = now or _now()
    if not isinstance(representative_is_manager, bool) or not isinstance(documents, dict):
        raise OrganizationRefused("invalid_request", 422)
    wanted = set(REQUIRED_DOCUMENT_KINDS) | (set() if representative_is_manager else {MANDATE})
    if set(documents) != wanted:
        raise OrganizationRefused("mandate_required" if set(documents) == set(REQUIRED_DOCUMENT_KINDS) else "invalid_files", 422)
    ids = list(documents.values())
    if len(set(ids)) != len(ids):
        raise OrganizationRefused("invalid_files", 422)

    organization, _ = _acting_representative(db, organization_account_id, actor_account_id)
    _require_submittable(organization)
    if not person_verified(db, actor_account_id):
        raise OrganizationRefused("identity_not_verified", 403)
    recent = db.scalar(
        select(func.count())
        .select_from(OrganizationSubmission)
        .where(
            OrganizationSubmission.organization_account_id == organization_account_id,
            OrganizationSubmission.submitted_at >= now - timedelta(days=1),
        )
    ) or 0
    if recent >= MAX_SUBMISSIONS_PER_DAY:
        raise OrganizationRefused("too_many_submissions", 429)
    # Toujours dans le même ordre : deux envois croisés ne s'attendent pas.
    for file_id in sorted(ids):
        _unattached_document(db, organization_account_id, file_id, now)

    # Refus des conditions : conditions.ConditionsError, que le canal traduit.
    if terms is not None:
        if not isinstance(terms, dict):
            raise OrganizationRefused("invalid_terms", 422)
        conditions.accept_for_organization(
            db,
            organization_account_id,
            actor_account_id,
            terms.get("documents"),
            surface=conditions.checked_surface(channel, terms.get("surface")),
            language=language,
            now=now,
        )
    conditions.require_organization(db, organization_account_id, now)

    submission = OrganizationSubmission(
        organization_account_id=organization_account_id,
        status="submitted",
        submitted_by_account_id=actor_account_id,
        submitted_at=now,
        representative_is_manager=representative_is_manager,
    )
    try:
        with db.begin_nested():
            db.add(submission)
            db.flush()
            for kind in DOCUMENT_KINDS:
                if kind in documents:
                    db.add(OrganizationSubmissionFile(submission_id=submission.id, kind=kind, file_id=documents[kind]))
            db.flush()
    except IntegrityError as error:
        # Un autre dossier vient d'être envoyé au même instant.
        raise OrganizationRefused("submission_conflict") from error
    previous = organization.status
    organization.status = "pending_verification"
    organization.updated_at = now
    record_event(
        db, organization_account_id, "dossier_submitted", actor_account_id=actor_account_id, now=now,
        submission_id=submission.id, previous_status=previous,
    )
    from backend.app import evenements

    evenements.organization_submitted(db, organization, submission)
    db.flush()
    return submission


def submission_files(db: Session, submission_id: int) -> dict[str, StoredFile]:
    rows = db.execute(
        select(OrganizationSubmissionFile.kind, StoredFile)
        .join(StoredFile, StoredFile.id == OrganizationSubmissionFile.file_id)
        .where(OrganizationSubmissionFile.submission_id == submission_id)
    ).all()
    return {kind: stored for kind, stored in rows}


def latest_submission(db: Session, organization_account_id: int) -> OrganizationSubmission | None:
    return db.scalars(
        select(OrganizationSubmission)
        .where(OrganizationSubmission.organization_account_id == organization_account_id)
        .order_by(OrganizationSubmission.id.desc())
        .limit(1)
    ).first()


def dossier_status(db: Session, organization_account_id: int, now: datetime | None = None) -> dict:
    """Où en est le dossier, pour l'app : dernier envoi et sa décision (la
    raison et le message de l'équipe s'il y en a), ce qui reste à accepter."""
    now = now or _now()
    organization = db.get(Organization, organization_account_id)
    submission = latest_submission(db, organization_account_id)
    try:
        terms_missing = conditions.organization_missing(db, organization_account_id, now)
        terms_available = True
    except conditions.ConditionsError:
        terms_missing, terms_available = [], False
    view = {
        "organization_status": organization.status,
        "can_submit": organization.status in SUBMITTABLE_STATUSES,
        "required_documents": list(REQUIRED_DOCUMENT_KINDS),
        "terms_missing": terms_missing,
        "terms_available": terms_available,
        "submission": None,
    }
    if submission is not None:
        view["submission"] = {
            "id": submission.id,
            "status": submission.status,
            "submitted_at": submission.submitted_at.isoformat(),
            "decided_at": submission.decided_at.isoformat() if submission.decided_at else None,
            "reason_code": submission.reason_code,
            "message": submission.message,
            "representative_is_manager": submission.representative_is_manager,
            "documents": sorted(submission_files(db, submission.id)),
        }
    return view


# --- Console : lecture et décision de l'équipe ----------------------------------


def submissions(db: Session, status: str | None, limit: int) -> list[OrganizationSubmission]:
    query = select(OrganizationSubmission)
    if status is not None:
        query = query.where(OrganizationSubmission.status == status)
    order = OrganizationSubmission.submitted_at.asc() if status == "submitted" else OrganizationSubmission.id.desc()
    return list(db.scalars(query.order_by(order).limit(max(1, min(limit, 100)))))


def pending_count(db: Session) -> int:
    return db.scalar(
        select(func.count()).select_from(OrganizationSubmission).where(OrganizationSubmission.status == "submitted")
    ) or 0


def file_reads(db: Session, submission_id: int) -> list[OrganizationFileRead]:
    return list(
        db.scalars(
            select(OrganizationFileRead)
            .where(OrganizationFileRead.submission_id == submission_id)
            .order_by(OrganizationFileRead.id.desc())
            .limit(100)
        )
    )


def events(db: Session, organization_account_id: int) -> list[OrganizationEvent]:
    return list(
        db.scalars(
            select(OrganizationEvent)
            .where(OrganizationEvent.organization_account_id == organization_account_id)
            .order_by(OrganizationEvent.id.desc())
            .limit(100)
        )
    )


def read_document(
    db: Session, *, submission_id: int, kind: str, reader_account_id: int, now: datetime | None = None
) -> tuple[StoredFile, bytes]:
    """Un document d'un dossier pour l'équipe. L'ouverture est inscrite et
    validée avant que le contenu ne soit lu : pas de lecture sans trace.
    L'appelant a vérifié que la personne est admin de la console."""
    now = now or _now()
    if kind not in DOCUMENT_KINDS:
        raise OrganizationRefused("file_not_found", 404)
    submission = db.get(OrganizationSubmission, submission_id)
    if submission is None:
        raise OrganizationRefused("organization_submission_not_found", 404)
    stored = submission_files(db, submission.id).get(kind)
    if stored is None:
        raise OrganizationRefused("file_not_found", 404)
    if stored.deleted_at is not None:
        raise OrganizationRefused("file_deleted", 410)
    db.add(OrganizationFileRead(submission_id=submission.id, file_id=stored.id, reader_account_id=reader_account_id, read_at=now))
    db.commit()
    try:
        return stored, fichiers.read(stored)
    except fichiers.FileRefused as refusal:
        raise OrganizationRefused(refusal.code, refusal.http_status) from refusal


def _decision_message(value) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise OrganizationRefused("invalid_request", 422)
    value = value.strip()
    if len(value) > MAX_DECISION_MESSAGE:
        raise OrganizationRefused("message_too_long", 422)
    return value or None


def decide_dossier(
    db: Session,
    *,
    submission_id: int,
    reviewer_account_id: int,
    action: str,
    checks: dict | None = None,
    reason_code: str | None = None,
    message: str | None = None,
    now: datetime | None = None,
) -> OrganizationSubmission:
    """Décision de l'équipe sur un dossier en attente (sans valider) :
    `approve` (entreprise vérifiée, nom définitif), `request_correction`
    (le représentant corrige et renvoie) ou `reject` (nom et numéros libérés).
    Rejouer la même décision rend le dossier tel quel. Une personne de
    l'équipe ne décide pas pour une entreprise dont elle est membre."""
    now = now or _now()
    if action not in DECISION_ACTIONS:
        raise OrganizationRefused("invalid_request", 422)
    found = db.get(OrganizationSubmission, submission_id)
    if found is None:
        raise OrganizationRefused("organization_submission_not_found", 404)
    # Même ordre de verrous que l'envoi : l'entreprise, puis le dossier.
    organization = organization_for_update(db, found.organization_account_id)
    submission = db.scalar(
        select(OrganizationSubmission).where(OrganizationSubmission.id == submission_id).with_for_update()
    )
    if _live_link(db, organization.account_id, reviewer_account_id) is not None:
        raise OrganizationRefused("reviewer_is_member", 403)
    final = DECISION_ACTIONS[action]
    if submission.status == final:
        return submission
    if submission.status != "submitted" or organization.status != "pending_verification":
        raise OrganizationRefused("organization_submission_not_pending")
    text = _decision_message(message)
    if action == "approve":
        needed = APPROVAL_CHECKS + (() if submission.representative_is_manager else (MANDATE_CHECK,))
        if not all((checks or {}).get(name) is True for name in needed):
            raise OrganizationRefused("checks_required", 422)
        if reason_code is not None:
            raise OrganizationRefused("invalid_request", 422)
        stored_reason, text = None, None
    else:
        if reason_code not in ORGANIZATION_DECISION_REASONS:
            raise OrganizationRefused("reason_required", 422)
        stored_reason = reason_code
    submission.status = final
    submission.decided_by_account_id = reviewer_account_id
    submission.decided_at = now
    submission.reason_code = stored_reason
    submission.message = text
    if action == "approve":
        organization.status = "verified"
        organization.verified_at = now
        organization.name_locked_at = now
    else:
        organization.status = final
    organization.updated_at = now
    record_event(
        db, organization.account_id, f"dossier_{final}", actor_account_id=reviewer_account_id, now=now,
        submission_id=submission.id, reason_code=stored_reason,
    )
    db.flush()
    from backend.app import evenements

    evenements.organization_decided(db, organization, submission, _representative(db, organization.account_id, "active"))
    db.flush()
    return submission


def purge_documents(db: Session, now: datetime | None = None) -> int:
    """Efface pour de bon les documents jamais joints à un dossier après
    `UNATTACHED_DOCUMENT_TTL`. Les documents d'un dossier envoyé restent :
    ils fondent la vérification de l'entreprise. Valide après chaque
    fichier ; idempotente. Rend le nombre de fichiers effacés."""
    now = now or _now()
    erased = 0
    due = db.scalars(
        select(StoredFile.id).where(
            StoredFile.purpose == ORGANIZATION_DOCUMENT_PURPOSE,
            StoredFile.deleted_at.is_(None),
            StoredFile.created_at < now - UNATTACHED_DOCUMENT_TTL,
            ~exists().where(OrganizationSubmissionFile.file_id == StoredFile.id),
        )
    ).all()
    for file_id in due:
        row = db.get(StoredFile, file_id, with_for_update=True)
        attached = db.scalar(select(exists().where(OrganizationSubmissionFile.file_id == file_id)))
        if row is None or row.deleted_at is not None or attached:
            db.rollback()
            continue
        fichiers.erase(row, now)
        db.commit()
        erased += 1
    return erased
