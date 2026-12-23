"""Mode maintenance : l'interrupteur `service` (backend/app/interrupteurs.py).

Décisions de Ben (23/12/2026) : un interrupteur de la console d'équipe, comme
les encaissements et les versements ; coupé, les bots et l'application
répondent « en maintenance » (`MAINTENANCE_CODE`, 503) ; à la réouverture,
chaque délai des clients encore en cours est repoussé du temps de la
maintenance.

Pendant la maintenance :

- l'API des bots et celle de l'application refusent toute demande
  (backend/app/main.py, backend/app/public.py), sauf celles d'un admin de
  Nexis Hub, qui garde tous ses outils (console, décisions, confirmation sur
  son téléphone, réouverture). Restent ouverts : l'état de santé et les
  retours des opérateurs de paiement, pour qu'aucun paiement ne se perde ; la
  vérification des paiements Mobile Money en attente continue.
- les délais qui font bouger de l'argent ou fermer une porte au client ne
  se déclenchent pas (`hold_running`) : libération automatique après 48 h,
  expiration des devis (72 h), exécution d'une décision de litige non
  contestée (3 jours), expiration d'une proposition d'accord amiable (48 h),
  expiration d'une offre de diagnostic (72 h) et fin d'un diagnostic réservé
  pas fait (24 h, backend/app/diagnostic.py).

À la réouverture, dans la transaction qui rouvre (`extend_deadlines`),
chacun de ces délais encore en cours au début de la maintenance est
repoussé du temps que la personne a perdu : la durée de la maintenance, ou,
pour un délai ouvert pendant la maintenance (décision prise par un admin),
le temps entre son ouverture et la réouverture. Un délai déjà échu avant la
coupure ne bouge pas : la personne avait eu tout son temps.

Ordre des verrous, toujours le même pour éviter tout interblocage : la ligne
`service` d'abord, la mission ensuite. Un délai en train de se déclencher
tient la ligne `service` en partage jusqu'à son commit ; couper ou rouvrir la
prend en exclusif, donc attend, et lit l'heure seulement après.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from backend.app.models import (
    SERVICE_SWITCH,
    BotMission,
    BotQuote,
    DiagnosticOffer,
    DisputeDecision,
    DisputeSettlementOffer,
    MissionDiagnostic,
    MoneySwitch,
)

MAINTENANCE_CODE = "maintenance"


def is_running(db: Session) -> bool:
    """Le service est-il ouvert ? Sans ligne : ouvert. Une base injoignable
    lève une erreur : la demande échoue, rien ne se passe."""
    row = db.get(MoneySwitch, SERVICE_SWITCH)
    return True if row is None else row.is_open


def hold_running(db: Session) -> None:
    """À appeler en tout premier dans la transaction d'un délai qui se
    déclenche (avant de verrouiller la mission). Tient la ligne `service` en
    partage jusqu'au commit ; service coupé : `MoneyError("maintenance")`,
    rien n'est fait."""
    from backend.app.ledger import MoneyError

    row = db.get(MoneySwitch, SERVICE_SWITCH, with_for_update={"read": True}, populate_existing=True)
    if row is not None and not row.is_open:
        raise MoneyError(MAINTENANCE_CODE, 503)


@dataclass(frozen=True)
class Extension:
    """Délais repoussés à une réouverture, pour le journal et les admins."""

    duration: timedelta
    releases: int = 0
    quotes: int = 0
    decisions: int = 0
    offers: int = 0
    diagnostics: int = 0
    diagnostic_offers: int = 0

    def summary(self) -> str:
        minutes = int(self.duration.total_seconds() // 60)
        hours, minutes = divmod(minutes, 60)
        length = f"{hours} h {minutes:02d}" if hours else f"{minutes} min"
        return (
            f"Délais en cours prolongés (maintenance de {length}) : "
            f"{self.releases} libération(s) automatique(s), {self.quotes} devis, "
            f"{self.decisions} décision(s) de litige, {self.offers} proposition(s) d'accord, "
            f"{self.diagnostics} diagnostic(s) réservé(s), {self.diagnostic_offers} offre(s) de diagnostic."
        )


def _lost(cut_at: datetime, reopened_at: datetime, opened_at: datetime | None) -> timedelta:
    """Temps perdu par la personne : depuis la coupure, ou depuis l'ouverture
    du délai s'il s'est ouvert pendant la maintenance."""
    start = cut_at if opened_at is None or opened_at < cut_at else opened_at
    return max(reopened_at - start, timedelta(0))


def extend_deadlines(db: Session, cut_at: datetime, reopened_at: datetime) -> Extension:
    """Repousse les délais encore en cours à la coupure (`> cut_at`), dans la
    transaction de la réouverture : ne valide rien elle-même. Appelée une
    seule fois par maintenance (`interrupteurs.switch` ne rouvre qu'un
    service coupé), donc jamais deux prolongations pour la même coupure."""
    counts = {"releases": 0, "quotes": 0, "decisions": 0, "offers": 0, "diagnostics": 0, "diagnostic_offers": 0}

    def push(rows, attribute: str, opened_at, key: str) -> None:
        for row in rows:
            lost = _lost(cut_at, reopened_at, opened_at(row))
            if lost:
                setattr(row, attribute, getattr(row, attribute) + lost)
                counts[key] += 1

    push(
        db.query(BotMission)
        .filter(BotMission.status == "awaiting_confirmation", BotMission.release_after > cut_at)
        .with_for_update(),
        "release_after",
        # L'heure de fin n'est pas gardée à part : toute la maintenance
        # compte (jamais moins que le temps perdu).
        lambda mission: None,
        "releases",
    )
    push(
        db.query(BotQuote).filter(BotQuote.status == "pending", BotQuote.valid_until > cut_at).with_for_update(),
        "valid_until",
        lambda quote: quote.created_at,
        "quotes",
    )
    push(
        db.query(DisputeDecision)
        .filter(
            DisputeDecision.contested_at.is_(None),
            DisputeDecision.executed_at.is_(None),
            DisputeDecision.execute_after > cut_at,
        )
        .with_for_update(),
        "execute_after",
        lambda decision: decision.decided_at,
        "decisions",
    )
    push(
        db.query(DisputeSettlementOffer)
        .filter(DisputeSettlementOffer.status == "pending", DisputeSettlementOffer.expires_at > cut_at)
        .with_for_update(),
        "expires_at",
        lambda offer: offer.proposed_at,
        "offers",
    )
    push(
        # Diagnostic réservé pas encore fait : le prestataire n'a pas pu
        # confirmer sa présence ni envoyer son diagnostic écrit.
        db.query(MissionDiagnostic)
        .filter(
            MissionDiagnostic.ended_at.is_(None),
            MissionDiagnostic.started_at.is_(None),
            MissionDiagnostic.reported_at.is_(None),
            MissionDiagnostic.deadline_at > cut_at,
        )
        .with_for_update(),
        "deadline_at",
        lambda row: row.booked_at,
        "diagnostics",
    )
    push(
        db.query(DiagnosticOffer)
        .filter(DiagnosticOffer.status == "pending", DiagnosticOffer.valid_until > cut_at)
        .with_for_update(),
        "valid_until",
        lambda offer: offer.created_at,
        "diagnostic_offers",
    )
    db.flush()
    return Extension(duration=reopened_at - cut_at, **counts)
