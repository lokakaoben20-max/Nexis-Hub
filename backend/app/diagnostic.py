"""Diagnostic avant devis (décisions de Ben du 11 et du 23 décembre 2026).

Seule source de vérité des règles du diagnostic. Les canaux (bots, Mini App,
apps) envoient des gestes ; ils ne décident ni du prix, ni de qui répond, ni
de l'échéance.

Règles
------
- **Qui en demande un.** La spécialité de la demande le dit (catalogue publié
  par l'équipe, `specialties.diagnostic_policy`) : obligatoire (« requis »),
  au choix du prestataire (« selon le besoin », « si panne »), ou aucun.
  Obligatoire : aucun devis n'est accepté avant le diagnostic.
- **Réglage du prestataire.** Il choisit une fois, pour toutes ses
  spécialités : diagnostic offert, ou payant à un prix en dollars d'au moins
  5 $. Chaque changement est journalisé. Tant qu'il n'a rien choisi, il ne
  peut pas proposer de diagnostic.
- **Offres.** Les prestataires prévenus de la demande (3 au plus) répondent
  par une offre de diagnostic, au prix de leur réglage à ce moment-là, copié
  dans l'offre. Le client voit les offres et en choisit une ; les autres
  offres et devis encore ouverts sont refusés dans la même transaction. Une
  offre est valable 72 heures, comme un devis.
- **Diagnostic fait.** Sur place : quand la présence est confirmée (code de
  présence ou appui du client, backend/app/presence.py). À distance : quand
  le prestataire envoie son diagnostic écrit, c'est-à-dire son constat avec
  son devis (crud.create_quote). Ensuite seul ce prestataire chiffre la
  demande, et le client paie le devis comme d'habitude ; sur place, le
  paiement du devis démarre le travail (le prestataire est déjà venu).
- **Fin sans diagnostic.** Sans diagnostic fait 24 heures après le choix de
  l'offre, la réservation prend fin et la demande est close. Sur place, le
  client peut l'annuler tant que le prestataire n'a pas dit « je suis
  arrivé ». « Ce n'est pas lui » y met fin aussi, et l'équipe est prévenue.

Argent
------
Ce module ne déplace aucun argent. Le diagnostic payant (paiement avant,
versement au prestataire au diagnostic fait, remboursement à la fin sans
diagnostic) passe par backend/app/ledger.py ; tant que ce n'est pas en place,
le serveur refuse tout diagnostic payant (`diagnostic_paid_unavailable`) :
il ne réserve jamais un diagnostic qu'il ne saurait pas encaisser.

Toutes les décisions sur une mission passent par le verrou de la mission :
deux gestes simultanés (le client choisit pendant qu'une offre expire, le
client annule pendant que le prestataire arrive) ne donnent qu'un résultat.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import evenements, ledger, maintenance, profils, specialties
from backend.app.models import (
    DIAGNOSTIC_MIN_FEE_USD,
    ON_SITE_MODE,
    REMOTE_MODE,
    BotMission,
    BotQuote,
    DiagnosticOffer,
    MissionAlert,
    MissionDiagnostic,
    MissionPresence,
    ProviderDiagnosticChange,
    ProviderProfile,
    Specialty,
)

OFFERED = "offered"
PAID = "paid"
CHOICES = (OFFERED, PAID)
REQUIRED = specialties.DIAGNOSTIC_REQUIRED
OPTIONAL = specialties.DIAGNOSTIC_OPTIONAL
NONE = specialties.DIAGNOSTIC_NONE

OFFER_VALIDITY = timedelta(hours=72)
# Délai pour faire le diagnostic après le choix de l'offre (Ben, 11/12 et 23/12).
DIAGNOSTIC_DELAY = timedelta(hours=24)
MAX_FEE_USD = Decimal("10000.00")
MIN_FINDINGS = 10
MAX_FINDINGS = 2000

# Statuts de la mission pendant le diagnostic. `diagnostic_booked` : offre
# choisie, diagnostic pas encore fait ; `diagnosing` : diagnostic fait, devis
# du prestataire attendu (ou expiré, à corriger).
BOOKED = "diagnostic_booked"
DIAGNOSING = "diagnosing"
CLOSED = "cancelled"
# Une demande reçoit des offres tant qu'aucune offre ni aucun devis n'est choisi.
OFFERABLE_STATUSES = {"pending", "quoted"}


class DiagnosticRefused(ValueError):
    """Refus métier : code stable pour le canal."""

    def __init__(self, code: str, http_status: int = 409):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def _utcnow() -> datetime:
    return ledger._utcnow()


# --- Ce que demande la mission ------------------------------------------------


def mission_policy(db: Session, mission: BotMission) -> str:
    """Diagnostic obligatoire, au choix du prestataire, ou aucun, d'après la
    spécialité de la demande telle qu'elle est publiée."""
    if mission.specialty_code is None or mission.mode is None:
        return NONE
    specialty = db.get(Specialty, (mission.service, mission.specialty_code))
    if specialty is None or specialty.diagnostic is None:
        return NONE
    return specialties.diagnostic_policy(specialty.diagnostic, mission.mode)


def booking(db: Session, mission_id: int) -> MissionDiagnostic | None:
    return db.get(MissionDiagnostic, mission_id)


def active_booking(db: Session, mission_id: int) -> MissionDiagnostic | None:
    """Réservation qui n'a pas pris fin (diagnostic à faire, ou fait)."""
    row = booking(db, mission_id)
    return row if row is not None and row.ended_at is None else None


def is_done(row: MissionDiagnostic | None) -> bool:
    return row is not None and row.ended_at is None and (row.started_at is not None or row.reported_at is not None)


def waiting_on_site(db: Session, mission: BotMission) -> MissionDiagnostic | None:
    """Diagnostic sur place réservé, prestataire attendu : c'est l'arrivée
    que la présence confirme."""
    row = active_booking(db, mission.mission_id)
    if row is None or row.mode != ON_SITE_MODE or row.started_at is not None or mission.status != BOOKED:
        return None
    return row


# --- Réglage du prestataire ------------------------------------------------------


def _fee_usd(value) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise DiagnosticRefused("diagnostic_fee_invalid", 422)
    try:
        fee = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise DiagnosticRefused("diagnostic_fee_invalid", 422) from None
    if not fee.is_finite() or fee != fee.quantize(ledger.CENT):
        raise DiagnosticRefused("diagnostic_fee_invalid", 422)
    if fee < DIAGNOSTIC_MIN_FEE_USD:
        raise DiagnosticRefused("diagnostic_fee_below_minimum", 422)
    if fee > MAX_FEE_USD:
        raise DiagnosticRefused("diagnostic_fee_invalid", 422)
    return fee.quantize(ledger.CENT)


def set_provider_choice(db: Session, account_id: int, choice: str, fee_usd=None) -> ProviderProfile:
    """Choix du prestataire : `offered`, ou `paid` avec son prix en dollars
    (5 $ minimum). Journalisé s'il change ; rejoué à l'identique, rien n'est
    écrit. Ne valide pas : l'appelant valide.

    Le diagnostic payant n'est pas encore encaissable : refusé
    (`diagnostic_paid_unavailable`), le prix est quand même vérifié avant."""
    if choice not in CHOICES:
        raise DiagnosticRefused("diagnostic_choice_invalid", 422)
    if choice == OFFERED:
        if fee_usd is not None:
            raise DiagnosticRefused("diagnostic_fee_not_allowed", 422)
        fee = None
    else:
        fee = _fee_usd(fee_usd)
        raise DiagnosticRefused("diagnostic_paid_unavailable", 409)
    provider = db.get(ProviderProfile, account_id, with_for_update=True)
    if provider is None:
        raise DiagnosticRefused("provider_profile_required", 404)
    if provider.diagnostic_choice == choice and provider.diagnostic_fee_usd == fee:
        return provider
    now = _utcnow()
    provider.diagnostic_choice = choice
    provider.diagnostic_fee_usd = fee
    provider.updated_at = now
    db.add(ProviderDiagnosticChange(account_id=account_id, choice=choice, fee_usd=fee, changed_at=now))
    db.flush()
    return provider


def provider_choice_view(provider: ProviderProfile | None) -> dict:
    if provider is None or provider.diagnostic_choice is None:
        return {"choice": None, "fee_usd": None, "min_fee_usd": str(DIAGNOSTIC_MIN_FEE_USD)}
    return {
        "choice": provider.diagnostic_choice,
        "fee_usd": str(provider.diagnostic_fee_usd) if provider.diagnostic_fee_usd is not None else None,
        "min_fee_usd": str(DIAGNOSTIC_MIN_FEE_USD),
    }


# --- Offres ------------------------------------------------------------------------


def _lock_mission(db: Session, mission_id: int) -> BotMission:
    mission = db.get(BotMission, mission_id, with_for_update=True, populate_existing=True)
    if mission is None:
        raise DiagnosticRefused("mission_not_found", 404)
    return mission


def _was_alerted(db: Session, mission_id: int, provider_account_id: int) -> bool:
    return db.scalar(
        select(MissionAlert.id).where(
            MissionAlert.mission_id == mission_id, MissionAlert.provider_account_id == provider_account_id
        )
    ) is not None


def has_responded(db: Session, mission_id: int, provider_account_id: int) -> bool:
    """Le prestataire a déjà répondu à la demande, par une offre de
    diagnostic ou par un devis."""
    offered = db.scalar(
        select(DiagnosticOffer.id).where(
            DiagnosticOffer.mission_id == mission_id, DiagnosticOffer.provider_account_id == provider_account_id
        )
    )
    quoted = db.scalar(
        select(BotQuote.id).where(BotQuote.mission_id == mission_id, BotQuote.provider_account_id == provider_account_id)
    )
    return offered is not None or quoted is not None


def create_offer(db: Session, mission_id: int, provider_account_id: int) -> DiagnosticOffer:
    """Réponse « je fais le diagnostic » d'un prestataire prévenu, au prix de
    son réglage. Écrit, valide, et renvoie l'offre."""
    mission = _lock_mission(db, mission_id)
    if mission.client_account_id == provider_account_id:
        raise DiagnosticRefused("provider_is_client")
    if not _was_alerted(db, mission_id, provider_account_id):
        raise DiagnosticRefused("provider_not_alerted", 403)
    if mission.status not in OFFERABLE_STATUSES or booking(db, mission_id) is not None:
        # Une mission réservée une fois ne reprend plus d'offre, même chiffrée
        # ensuite (`quoted`) : seul le prestataire du diagnostic continue.
        raise DiagnosticRefused("mission_not_open")
    if mission_policy(db, mission) == NONE:
        raise DiagnosticRefused("diagnostic_not_offered_for_mission")
    if not profils.can_quote_at_place(db, provider_account_id, mission.place_type, lock=True):
        raise DiagnosticRefused("provider_place_not_eligible", 403)
    provider = db.get(ProviderProfile, provider_account_id)
    if provider is None or provider.diagnostic_choice is None:
        raise DiagnosticRefused("diagnostic_choice_required")
    if has_responded(db, mission_id, provider_account_id):
        raise DiagnosticRefused("already_responded")
    if provider.diagnostic_choice != OFFERED:
        # Prix payant enregistré avant que l'encaissement existe : jamais
        # proposé tant que le serveur ne sait pas l'encaisser.
        raise DiagnosticRefused("diagnostic_paid_unavailable")
    now = _utcnow()
    offer = DiagnosticOffer(
        mission_id=mission_id,
        provider_account_id=provider_account_id,
        fee=ledger.ZERO,
        currency=mission.currency,
        status="pending",
        created_at=now,
        valid_until=now + OFFER_VALIDITY,
    )
    db.add(offer)
    db.flush()
    # Il a répondu : ses refus d'affilée repartent de zéro, comme pour un devis.
    profils.reset_declined_alerts(db, provider_account_id)
    evenements.diagnostic_offer_created(db, offer, mission)
    db.commit()
    db.refresh(offer)
    return offer


def mission_offers(db: Session, mission_id: int) -> list[DiagnosticOffer]:
    return list(db.scalars(select(DiagnosticOffer).where(DiagnosticOffer.mission_id == mission_id).order_by(DiagnosticOffer.id)))


def _offer_for_client(db: Session, offer_id: int, client_account_id: int) -> tuple[DiagnosticOffer, BotMission] | None:
    offer = db.get(DiagnosticOffer, offer_id)
    if offer is None:
        return None
    mission = db.get(BotMission, offer.mission_id)
    if mission is None or mission.client_account_id != client_account_id:
        # Comme un numéro inconnu : on ne confirme pas qu'une offre existe.
        return None
    mission = _lock_mission(db, offer.mission_id)
    db.refresh(offer)
    return offer, mission


def _require_offer_open(offer: DiagnosticOffer, now: datetime) -> None:
    if offer.status == "expired" or (offer.status == "pending" and now >= offer.valid_until):
        raise DiagnosticRefused("diagnostic_offer_expired")
    if offer.status != "pending":
        raise DiagnosticRefused("diagnostic_offer_not_open")


def decide_accept_offer(db: Session, offer_id: int, client_account_id: int) -> DiagnosticOffer | None:
    """Le client choisit cette offre : le diagnostic est réservé auprès de ce
    prestataire, l'échéance de 24 heures commence. Les autres offres et les
    devis encore ouverts sont refusés. Écrit sans valider (l'appelant valide
    avec sa clé d'idempotence) ; rejoué, rend la même offre."""
    found = _offer_for_client(db, offer_id, client_account_id)
    if found is None:
        return None
    offer, mission = found
    if offer.status == "accepted":
        return offer
    now = _utcnow()
    _require_offer_open(offer, now)
    if mission.status not in OFFERABLE_STATUSES or booking(db, mission.mission_id) is not None:
        raise DiagnosticRefused("mission_not_open")
    if offer.fee > ledger.ZERO:
        raise DiagnosticRefused("diagnostic_paid_unavailable")
    if mission_policy(db, mission) == NONE:
        # Spécialité reclassée par l'équipe depuis l'offre.
        raise DiagnosticRefused("diagnostic_not_offered_for_mission")

    offer.status = "accepted"
    for other in mission_offers(db, mission.mission_id):
        if other.id != offer.id and other.status == "pending":
            other.status = "rejected"
    for quote in db.scalars(select(BotQuote).where(BotQuote.mission_id == mission.mission_id, BotQuote.status == "pending")):
        quote.status = "rejected"
    mission.provider_account_id = offer.provider_account_id
    mission.provider_telegram_id = ledger.telegram_id_of(db, offer.provider_account_id)
    mission.status = BOOKED
    mission.status_changed_at = now
    db.add(
        MissionDiagnostic(
            mission_id=mission.mission_id,
            offer_id=offer.id,
            provider_account_id=offer.provider_account_id,
            fee=offer.fee,
            currency=offer.currency,
            mode=mission.mode,
            booked_at=now,
            deadline_at=now + DIAGNOSTIC_DELAY,
        )
    )
    db.flush()
    evenements.diagnostic_booked(db, mission, offer)
    db.flush()
    return offer


def decide_reject_offer(db: Session, offer_id: int, client_account_id: int) -> DiagnosticOffer | None:
    """Le client écarte cette offre. Rejoué : même offre."""
    found = _offer_for_client(db, offer_id, client_account_id)
    if found is None:
        return None
    offer, mission = found
    if offer.status == "rejected":
        return offer
    if offer.status != "pending":
        raise DiagnosticRefused("diagnostic_offer_not_open")
    offer.status = "rejected"
    evenements.diagnostic_offer_rejected(db, offer, mission)
    db.flush()
    return offer


# --- Diagnostic fait ------------------------------------------------------------


def mark_started_on_site(db: Session, mission: BotMission, now: datetime) -> MissionDiagnostic:
    """Présence confirmée pour un diagnostic sur place : le diagnostic est
    fait (commencé). L'appelant tient le verrou de la mission et valide."""
    row = waiting_on_site(db, mission)
    if row is None:
        raise ledger.MoneyError("invalid_state", mission=mission)
    row.started_at = now
    mission.status = DIAGNOSING
    mission.status_changed_at = now
    return row


def checked_findings(findings) -> str:
    text = " ".join(str(findings or "").split())
    if not MIN_FINDINGS <= len(text) <= MAX_FINDINGS:
        raise DiagnosticRefused("diagnostic_findings_invalid", 422)
    return text


def quote_guard(db: Session, mission: BotMission, provider_account_id: int, findings) -> str | None:
    """Ce que le diagnostic impose à un devis, mission verrouillée par
    l'appelant. Rend le constat à enregistrer avec ce devis (premier devis
    après un diagnostic), ou None.

    - réservation en cours : seul le prestataire réservé chiffre, et
      seulement une fois le diagnostic fait (sur place : présence confirmée ;
      à distance : le devis lui-même est le diagnostic écrit) ; le premier
      devis porte le constat ;
    - aucune réservation : refus si le diagnostic est obligatoire."""
    row = active_booking(db, mission.mission_id)
    if row is None:
        if mission.status in (BOOKED, DIAGNOSING):
            raise DiagnosticRefused("mission_not_open")
        if mission_policy(db, mission) == REQUIRED:
            raise DiagnosticRefused("diagnostic_required")
        if findings:
            raise DiagnosticRefused("diagnostic_findings_not_expected", 422)
        return None
    if provider_account_id != row.provider_account_id:
        raise DiagnosticRefused("mission_not_open")
    if row.mode == ON_SITE_MODE and row.started_at is None:
        raise DiagnosticRefused("diagnostic_not_done")
    if mission.status not in (BOOKED, DIAGNOSING, "quoted"):
        raise DiagnosticRefused("mission_not_open")
    if row.reported_at is None:
        return checked_findings(findings)
    if findings:
        raise DiagnosticRefused("diagnostic_findings_not_expected", 422)
    return None


def record_report(db: Session, mission: BotMission, findings: str, now: datetime) -> None:
    """Premier devis après le diagnostic : le constat est enregistré avec lui
    (à distance, c'est le diagnostic écrit qui fait le diagnostic)."""
    row = active_booking(db, mission.mission_id)
    row.findings = findings
    row.reported_at = now


def status_after_quote_expiry(db: Session, mission: BotMission) -> str:
    """Statut d'une mission dont le dernier devis ouvert a expiré : retour aux
    réponses, ou au devis attendu du prestataire qui a fait le diagnostic."""
    return DIAGNOSING if is_done(active_booking(db, mission.mission_id)) else "pending"


def work_starts_at_funding(db: Session, mission: BotMission) -> bool:
    """Après un diagnostic sur place, le paiement du devis démarre le travail :
    le prestataire est déjà venu, sa présence est prouvée (Ben, 23/12)."""
    row = active_booking(db, mission.mission_id)
    return row is not None and row.mode == ON_SITE_MODE and row.started_at is not None


# --- Fin sans diagnostic ---------------------------------------------------------


def _end(db: Session, mission: BotMission, row: MissionDiagnostic, reason: str, now: datetime) -> None:
    row.ended_at = now
    row.end_reason = reason
    mission.status = CLOSED
    mission.status_changed_at = now


AFTER_DIAGNOSIS = {DIAGNOSING, "quoted"}


def _client_may_stop(db: Session, mission: BotMission, row: MissionDiagnostic) -> bool:
    """Le client arrête la demande : sur place avant « je suis arrivé », ou,
    sur place comme à distance, une fois le diagnostic fait et tant qu'aucun
    devis n'est payé (il ne poursuit pas, Ben 11/12)."""
    if row.ended_at is not None:
        return False
    if is_done(row):
        return mission.status in AFTER_DIAGNOSIS
    if row.mode != ON_SITE_MODE or mission.status != BOOKED or row.started_at is not None:
        # À distance, seule l'échéance de 24 heures met fin au diagnostic.
        return False
    presence = db.get(MissionPresence, mission.mission_id)
    return presence is None or presence.arrival_declared_at is None


def cancel_by_client(db: Session, mission_id: int, client_account_id: int) -> BotMission:
    """Le client arrête la demande pendant ou après le diagnostic
    (`_client_may_stop`). Écrit sans valider. Rejoué : même mission."""
    mission = _lock_mission(db, mission_id)
    if mission.client_account_id != client_account_id:
        raise DiagnosticRefused("not_mission_client", 403)
    row = booking(db, mission_id)
    if row is None:
        raise DiagnosticRefused("diagnostic_not_booked")
    if row.end_reason in ("client_cancelled", "client_stopped"):
        return mission
    if row.ended_at is None and is_done(row):
        if mission.status not in AFTER_DIAGNOSIS:
            raise DiagnosticRefused("diagnostic_not_cancellable")
        for quote in db.scalars(select(BotQuote).where(BotQuote.mission_id == mission_id, BotQuote.status == "pending")):
            quote.status = "rejected"
        _end(db, mission, row, "client_stopped", _utcnow())
        evenements.diagnostic_stopped(db, mission)
        db.flush()
        return mission
    if row.ended_at is not None or mission.status != BOOKED or row.started_at is not None:
        raise DiagnosticRefused("diagnostic_not_cancellable")
    if row.mode != ON_SITE_MODE:
        # À distance, seule l'échéance de 24 heures met fin au diagnostic.
        raise DiagnosticRefused("diagnostic_not_cancellable")
    presence = db.get(MissionPresence, mission_id)
    if presence is not None and presence.arrival_declared_at is not None:
        raise DiagnosticRefused("provider_already_arrived")
    _end(db, mission, row, "client_cancelled", _utcnow())
    evenements.diagnostic_cancelled(db, mission)
    db.flush()
    return mission


def end_for_wrong_person(db: Session, mission: BotMission) -> None:
    """« Ce n'est pas lui » pendant un diagnostic sur place : la réservation
    prend fin, la demande est close, le prestataire et l'équipe sont
    prévenus. L'appelant tient le verrou et valide."""
    row = waiting_on_site(db, mission)
    if row is None:
        raise ledger.MoneyError("invalid_state", mission=mission)
    _end(db, mission, row, "wrong_person", _utcnow())


def find_lapsed(db: Session, now: datetime) -> list[int]:
    return list(
        db.scalars(
            select(MissionDiagnostic.mission_id).where(
                MissionDiagnostic.ended_at.is_(None),
                MissionDiagnostic.started_at.is_(None),
                MissionDiagnostic.reported_at.is_(None),
                MissionDiagnostic.deadline_at <= now,
            )
        )
    )


def lapse(db: Session, mission_id: int, now: datetime | None = None) -> bool:
    """Diagnostic pas fait à l'échéance : la réservation prend fin, la demande
    est close, client et prestataire sont prévenus. Tout est revérifié sous
    le verrou ; une mission déjà réglée autrement n'est pas touchée. Écrit et
    valide ; rend True si cet appel y a mis fin."""
    now = now or _utcnow()
    # En tout premier, avant le verrou de la mission : rien pendant une
    # maintenance, l'échéance sera repoussée à la réouverture.
    maintenance.hold_running(db)
    mission = _lock_mission(db, mission_id)
    row = booking(db, mission_id)
    db.refresh(row) if row is not None else None
    if (
        row is None
        or row.ended_at is not None
        or row.started_at is not None
        or row.reported_at is not None
        or row.deadline_at > now
        or mission.status != BOOKED
    ):
        db.rollback()
        return False
    _end(db, mission, row, "lapsed", now)
    evenements.diagnostic_lapsed(db, mission)
    db.commit()
    return True


def expire_offers(db: Session, now: datetime) -> int:
    """Range en `expired` les offres restées sans réponse au-delà de leur
    validité (le choix refuse déjà une offre périmée). Rien pendant une
    maintenance."""
    maintenance.hold_running(db)
    stale = list(
        db.scalars(
            select(DiagnosticOffer)
            .where(DiagnosticOffer.status == "pending", DiagnosticOffer.valid_until <= now)
            .with_for_update()
        )
    )
    for offer in stale:
        offer.status = "expired"
    db.commit()
    return len(stale)


# --- Vues -------------------------------------------------------------------------


def offer_view(db: Session, offer: DiagnosticOffer) -> dict:
    provider = profils.provider_profile(db, offer.provider_account_id)
    return {
        "id": offer.id,
        "mission_id": offer.mission_id,
        "provider_account_id": offer.provider_account_id,
        "provider": evenements.provider_trust(provider) | {"name": provider.full_name if provider is not None else None},
        "offered": offer.fee == ledger.ZERO,
        "fee": str(offer.fee),
        "currency": offer.currency,
        "status": offer.status,
        "created_at": offer.created_at.isoformat(),
        "valid_until": offer.valid_until.isoformat(),
    }


def mission_view(db: Session, mission: BotMission, role: str | None, viewer_account_id: int | None = None) -> dict:
    """Le diagnostic d'une mission tel que le voit `role` (client, provider,
    admin) : ce que la spécialité demande, la réservation, et pour le client
    et l'admin les offres reçues."""
    row = booking(db, mission.mission_id)
    view = {"policy": mission_policy(db, mission), "booking": None}
    # Le constat et la réservation ne regardent que le client, l'équipe et le
    # prestataire du diagnostic, jamais les autres prestataires prévenus.
    if row is not None and (role in ("client", "admin") or (role == "provider" and viewer_account_id == row.provider_account_id)):
        cancellable = _client_may_stop(db, mission, row)
        view["booking"] = {
            "offer_id": row.offer_id,
            "provider_account_id": row.provider_account_id,
            "offered": row.fee == ledger.ZERO,
            "fee": str(row.fee),
            "currency": row.currency,
            "mode": row.mode,
            "booked_at": row.booked_at.isoformat(),
            "deadline_at": row.deadline_at.isoformat(),
            "done": is_done(row),
            "started_at": row.started_at.isoformat() if row.started_at else None,
            "reported_at": row.reported_at.isoformat() if row.reported_at else None,
            "findings": row.findings,
            "ended_at": row.ended_at.isoformat() if row.ended_at else None,
            "end_reason": row.end_reason,
            "client_can_cancel": role in ("client", "admin") and cancellable,
        }
    if role in ("client", "admin"):
        view["offers"] = [offer_view(db, offer) for offer in mission_offers(db, mission.mission_id)]
    return view


__all__ = [
    "OFFERED", "PAID", "REQUIRED", "OPTIONAL", "NONE", "REMOTE_MODE", "DiagnosticRefused",
]
