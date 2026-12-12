"""Ce que voit et décide l'équipe NexisHub, pour l'application des admins
(backend/app/public.py, section Admin) et la console d'équipe
(backend/app/console.py).

Décision de Ben du 12/12/2026 : les décisions qui font bouger de l'argent
se prennent par le compte de l'admin, jamais par un identifiant Telegram,
et chacune est confirmée sur son téléphone vérifié. Ce module ne contrôle
ni la signature ni le téléphone : l'appelant l'a fait. Il dit ce que chaque
décision est (`describe`, pour l'écran de confirmation) et l'exécute
(`execute`), avec les mêmes règles métier que le bot.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from backend.app import crud, interrupteurs, ledger, mobile_money, profils
from backend.app.models import MONEY_SWITCHES, BotMission, PaymentIntent, Payout

PAYOUT_LIST_STATUSES = ("awaiting_approval", "processing", "succeeded", "failed", "rejected")

MISSION_FIELDS = (
    "mission_id",
    "service",
    "specialty_code",
    "specialty_sheet",
    "mode",
    "place_type",
    "commune",
    "currency",
    "description",
    "urgent",
    "status",
    "payment_status",
    "commission_amount",
    "tola_fee",
    "aggregator_fee",
    "total_client",
    "net_provider",
    "dispute_reason",
)

# Décisions qui font bouger de l'argent : confirmées sur le téléphone de
# l'admin. Couper un flux n'en fait pas partie (il arrête l'argent).
PAYOUT_APPROVE = "payout_approve"
PAYOUT_REJECT = "payout_reject"
DISPUTE_DECIDE = "dispute_decide"
MISMATCH_RESOLVE = "mismatch_resolve"
SWITCH_OPEN = "switch_open"
MONEY_ACTIONS = (PAYOUT_APPROVE, PAYOUT_REJECT, DISPUTE_DECIDE, MISMATCH_RESOLVE, SWITCH_OPEN)


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _is_internal(key: str) -> bool:
    lowered = key.lower()
    return "telegram" in lowered or "external_id" in lowered


def public_view(value: Any) -> Any:
    """Retire de toute réponse les champs d'identité de canal."""
    if isinstance(value, dict):
        return {key: public_view(item) for key, item in value.items() if not _is_internal(key)}
    if isinstance(value, list):
        return [public_view(item) for item in value]
    return value


def mission_view(mission: BotMission) -> dict[str, Any]:
    data = {field: getattr(mission, field) for field in MISSION_FIELDS}
    data["dispute_deadline"] = iso(mission.dispute_deadline)
    data["release_after"] = iso(mission.release_after)
    return data


def person_name(db: Session, account_id: int | None) -> str | None:
    if account_id is None:
        return None
    provider = profils.provider_profile(db, account_id)
    if provider is not None:
        return provider.full_name
    client = profils.client_profile(db, account_id)
    return client.first_name if client is not None else None


# --- Vues ----------------------------------------------------------------------


def payout_view(db: Session, payout: Payout, viewer_account_id: int) -> dict[str, Any]:
    """Retrait vu par l'admin : numéro complet (il le vérifie avant de
    valider), et si c'est le sien (il ne peut pas le valider)."""
    return {
        "id": payout.id,
        "reference": payout.reference,
        "status": payout.status,
        "requested_by_name": person_name(db, payout.account_id),
        "own": payout.account_id == viewer_account_id,
        "amount": str(payout.amount),
        "fee": str(payout.fee),
        "net": str(payout.amount - payout.fee),
        "currency": payout.currency,
        "operator": payout.operator,
        "phone": payout.phone,
        "needs_review_reason": payout.needs_review_reason,
        "failure_reason": payout.failure_reason,
        "created_at": iso(payout.created_at),
    }


def dispute_view(db: Session, mission: BotMission, viewer_account_id: int) -> dict[str, Any]:
    """Litige vu par l'admin, avec ses décisions : qui les a prises n'est dit
    que par `decided_by_me` (une révision vient d'une autre personne)."""
    return public_view(
        {
            **mission_view(mission),
            "client_name": person_name(db, mission.client_account_id),
            "provider_name": person_name(db, mission.provider_account_id),
            "money": ledger.mission_money_state(db, mission.mission_id),
            "decisions": [
                {
                    **ledger.dispute_decision_view(decision),
                    "decided_by_me": decision.decided_by_account_id == viewer_account_id,
                    "contest_reason": decision.contest_reason,
                }
                for decision in ledger.dispute_decisions(db, mission.mission_id)
            ],
        }
    )


def mismatch_view(db: Session, intent: PaymentIntent) -> dict[str, Any]:
    return {
        "id": intent.id,
        "reference": intent.reference,
        "mission_id": intent.mission_id,
        "status": intent.status,
        "client_name": person_name(db, intent.account_id),
        "operator": intent.operator,
        "phone": intent.phone,
        "amount": str(intent.amount),
        "currency": intent.currency,
        "received_amount": str(intent.received_amount) if intent.received_amount is not None else None,
        "received_currency": intent.received_currency,
        "failure_reason": intent.failure_reason,
    }


def switches_view(db: Session) -> list[dict[str, Any]]:
    return [
        {key: value for key, value in switch.items() if key != "changed_by_telegram_id"}
        for switch in interrupteurs.state(db)
    ]


def payouts(db: Session, status: str, limit: int) -> list[Payout]:
    return db.query(Payout).filter(Payout.status == status).order_by(Payout.id).limit(max(1, min(limit, 50))).all()


def disputes(db: Session, limit: int) -> list[BotMission]:
    return crud.admin_missions(db, status="disputed", limit=max(1, min(limit, 50)))


def mismatches(db: Session, limit: int) -> list[PaymentIntent]:
    return mobile_money.list_mismatches(db, max(1, min(limit, 50)))


def summary(db: Session) -> dict[str, int]:
    """Ce qui attend l'équipe, pour l'accueil de la console."""
    return {
        "payouts": db.query(Payout).filter(Payout.status == "awaiting_approval").count(),
        "disputes": db.query(BotMission).filter(BotMission.status == "disputed").count(),
        "mismatches": len(mobile_money.list_mismatches(db, 50)),
    }


# --- Décisions d'argent ---------------------------------------------------------


class DecisionRefused(Exception):
    """Décision impossible telle quelle (cible inconnue, choix invalide)."""

    def __init__(self, code: str, http_status: int = 400):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def check_params(action: str, params: dict) -> dict:
    """Paramètres d'une décision, validés et réduits à ce qui sert."""
    params = params or {}
    if action == PAYOUT_APPROVE:
        return {}
    if action == PAYOUT_REJECT:
        reason = params.get("reason") or ""
        if not isinstance(reason, str) or len(reason) > 255:
            raise DecisionRefused("invalid_request", 422)
        return {"reason": reason}
    if action == DISPUTE_DECIDE:
        decision = params.get("decision")
        if decision not in ledger.DISPUTE_DECISIONS:
            raise DecisionRefused("invalid_request", 422)
        percentage = params.get("provider_percentage")
        if percentage is not None:
            if isinstance(percentage, bool) or not isinstance(percentage, (int, float)) or not 0 <= percentage <= 100:
                raise DecisionRefused("invalid_request", 422)
        return {"decision": decision, "provider_percentage": percentage}
    if action == MISMATCH_RESOLVE:
        if params.get("decision") not in mobile_money.MISMATCH_DECISIONS:
            raise DecisionRefused("invalid_request", 422)
        return {"decision": params["decision"]}
    if action == SWITCH_OPEN:
        reason = params.get("reason")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > interrupteurs.MAX_REASON_LENGTH:
            raise DecisionRefused("invalid_request", 422)
        return {"reason": reason.strip()}
    raise DecisionRefused("unknown_action", 422)


def describe(db: Session, action: str, target: str, params: dict, viewer_account_id: int) -> dict[str, Any]:
    """Ce que l'admin confirme sur son téléphone : qui, combien, vers où.
    Lu au moment de confirmer, jamais recopié de la console."""
    if action in (PAYOUT_APPROVE, PAYOUT_REJECT):
        payout = db.get(Payout, _int(target))
        if payout is None:
            raise DecisionRefused("payout_not_found", 404)
        view = payout_view(db, payout, viewer_account_id)
        return {"payout": view, "reason": params.get("reason")}
    if action == DISPUTE_DECIDE:
        mission = db.get(BotMission, _int(target))
        if mission is None or mission.status != "disputed":
            raise DecisionRefused("dispute_not_found", 404)
        percentage = params.get("provider_percentage")
        decision = params["decision"]
        return {
            "dispute": {
                "mission_id": mission.mission_id,
                "service": mission.service,
                "commune": mission.commune,
                "currency": mission.currency,
                "client_name": person_name(db, mission.client_account_id),
                "provider_name": person_name(db, mission.provider_account_id),
                "total_client": str(mission.total_client),
                "net_provider": str(mission.net_provider),
                "decision": decision,
                "provider_percentage": percentage,
            }
        }
    if action == MISMATCH_RESOLVE:
        intent = db.get(PaymentIntent, _int(target))
        if intent is None:
            raise DecisionRefused("payment_intent_not_found", 404)
        return {"intent": mismatch_view(db, intent), "decision": params["decision"]}
    if action == SWITCH_OPEN:
        if target not in MONEY_SWITCHES:
            raise DecisionRefused("unknown_switch", 404)
        return {"switch": target, "reason": params["reason"]}
    raise DecisionRefused("unknown_action", 422)


def execute(db: Session, action: str, target: str, params: dict, admin_account_id: int) -> dict[str, Any]:
    """Exécute la décision au nom de l'admin. `ledger.MoneyError` remonte
    telle quelle (règle métier refusée : propre retrait, déjà décidé...)."""
    if action == PAYOUT_APPROVE:
        payout = mobile_money.approve_payout(db, _int(target), admin_account_id=admin_account_id)
        return {"payout": payout_view(db, payout, admin_account_id)}
    if action == PAYOUT_REJECT:
        payout = mobile_money.reject_payout(
            db, _int(target), reason=params.get("reason") or "", admin_account_id=admin_account_id
        )
        return {"payout": payout_view(db, payout, admin_account_id)}
    if action == DISPUTE_DECIDE:
        mission = ledger.decide_dispute(
            db,
            _int(target),
            decision=params["decision"],
            admin_account_id=admin_account_id,
            admin_telegram_id=None,
            provider_percentage=params.get("provider_percentage"),
        )
        return {"dispute": dispute_view(db, mission, admin_account_id)}
    if action == MISMATCH_RESOLVE:
        intent, _ = mobile_money.resolve_mismatch(
            db, _int(target), None, params["decision"], admin_account_id=admin_account_id
        )
        return {"intent": mismatch_view(db, intent)}
    if action == SWITCH_OPEN:
        _, changed = interrupteurs.switch(
            db, target, open=True, reason=params["reason"], source="app", by_account_id=admin_account_id
        )
        return {"changed": changed, "switches": switches_view(db)}
    raise DecisionRefused("unknown_action", 422)


def _int(target: str) -> int:
    try:
        value = int(target)
    except (TypeError, ValueError):
        raise DecisionRefused("invalid_request", 422)
    if not 0 < value < 2**31:
        raise DecisionRefused("invalid_request", 422)
    return value
