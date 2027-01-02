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

from backend.app import crud, diagnostic, fichiers, identite, interrupteurs, ledger, mobile_money, organisations, photos_profil, profils, taux
from backend.app.models import (
    SWITCHES,
    BotMission,
    ClientProfile,
    ClientServiceRequest,
    PaymentIntent,
    Payout,
    ProviderProfile,
    ProviderServiceAddition,
    ProviderServiceRequest,
    Service,
    StoredFile,
)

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
# Diagnostic payant (décisions de Ben du 23/12 et du 24/12/2026) : le taux du
# dollar en francs fixe les prix proposés aux clients ; l'argent d'un
# diagnostic bloqué après « Ce n'est pas lui » est tranché par l'équipe.
RATE_SET = "rate_set"
DIAGNOSTIC_HELD_DECIDE = "diagnostic_held_decide"
MONEY_ACTIONS = (
    PAYOUT_APPROVE,
    PAYOUT_REJECT,
    DISPUTE_DECIDE,
    MISMATCH_RESOLVE,
    SWITCH_OPEN,
    RATE_SET,
    DIAGNOSTIC_HELD_DECIDE,
)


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


def held_diagnostic_view(db: Session, mission: BotMission) -> dict[str, Any]:
    """Diagnostic payant dont l'argent attend l'équipe (« Ce n'est pas lui »)."""
    row = diagnostic.booking(db, mission.mission_id)
    funding = ledger.diagnostic_funding(db, mission.mission_id)
    details = (funding.details or {}) if funding is not None else {}
    return {
        "mission_id": mission.mission_id,
        "service": mission.service,
        "commune": mission.commune,
        "mode": mission.mode,
        "client_name": person_name(db, mission.client_account_id),
        "provider_name": person_name(db, row.provider_account_id) if row is not None else None,
        "amount": details.get("total"),
        "currency": details.get("currency"),
        "reported_at": iso(row.ended_at) if row is not None else None,
    }


def held_diagnostics(db: Session, limit: int) -> list[BotMission]:
    return diagnostic.held_missions(db, max(1, min(limit, 50)))


def rate_view(db: Session) -> dict[str, Any]:
    return {"current": taux.view(taux.current(db)), "min": str(taux.MIN_RATE), "max": str(taux.MAX_RATE)}


def summary(db: Session) -> dict[str, int]:
    """Ce qui attend l'équipe, pour l'accueil de la console."""
    return {
        "payouts": db.query(Payout).filter(Payout.status == "awaiting_approval").count(),
        "disputes": db.query(BotMission).filter(BotMission.status == "disputed").count(),
        "mismatches": len(mobile_money.list_mismatches(db, 50)),
        "held_diagnostics": len(diagnostic.held_missions(db, 50)),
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
    if action == RATE_SET:
        reason = params.get("reason")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > taux.MAX_REASON_LENGTH:
            raise DecisionRefused("invalid_request", 422)
        rate = params.get("rate")
        if not isinstance(rate, str):
            # Le taux voyage en texte (« 2850.00 ») : jamais d'arrondi de flottant.
            raise DecisionRefused("rate_invalid", 422)
        try:
            checked = taux.checked_rate(rate)
        except taux.RateRefused as error:
            raise DecisionRefused(error.code, error.http_status) from error
        return {"rate": str(checked), "reason": reason.strip()}
    if action == DIAGNOSTIC_HELD_DECIDE:
        if params.get("decision") not in diagnostic.HELD_DECISIONS:
            raise DecisionRefused("invalid_request", 422)
        return {"decision": params["decision"]}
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
        if target not in SWITCHES:
            raise DecisionRefused("unknown_switch", 404)
        return {"switch": target, "reason": params["reason"]}
    if action == RATE_SET:
        if target != taux.CDF:
            raise DecisionRefused("invalid_request", 422)
        current = taux.current(db)
        return {
            "rate": {
                "currency": taux.CDF,
                "new_rate": params["rate"],
                "current_rate": str(current.rate) if current is not None else None,
                "reason": params["reason"],
            }
        }
    if action == DIAGNOSTIC_HELD_DECIDE:
        mission = db.get(BotMission, _int(target))
        if mission is None or not diagnostic.is_held(db, mission.mission_id):
            raise DecisionRefused("diagnostic_not_held", 404)
        try:
            # Refusé avant le téléphone, pas seulement à l'exécution.
            diagnostic.require_not_party(mission, diagnostic.booking(db, mission.mission_id), viewer_account_id)
        except diagnostic.DiagnosticRefused as error:
            raise DecisionRefused(error.code, error.http_status) from error
        return {"diagnostic": {**held_diagnostic_view(db, mission), "decision": params["decision"]}}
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
    if action == RATE_SET:
        if target != taux.CDF:
            raise DecisionRefused("invalid_request", 422)
        try:
            _, changed = taux.set_rate(db, params["rate"], params["reason"], admin_account_id)
        except taux.RateRefused as error:
            raise DecisionRefused(error.code, error.http_status) from error
        db.commit()
        return {"changed": changed, "rate": rate_view(db)}
    if action == DIAGNOSTIC_HELD_DECIDE:
        try:
            mission = diagnostic.decide_held(db, _int(target), params["decision"], admin_account_id)
        except diagnostic.DiagnosticRefused as error:
            raise DecisionRefused(error.code, error.http_status) from error
        return {"diagnostic": {"mission_id": mission.mission_id, "money": ledger.diagnostic_money_state(db, mission.mission_id)}}
    raise DecisionRefused("unknown_action", 422)


def _int(target: str) -> int:
    try:
        value = int(target)
    except (TypeError, ValueError):
        raise DecisionRefused("invalid_request", 422)
    if not 0 < value < 2**31:
        raise DecisionRefused("invalid_request", 422)
    return value


# --- Équipe : prestataires, services, demandes, missions, clients ---------------
# Ces décisions ne font pas bouger d'argent : prises depuis la console sans
# confirmation au téléphone, avec les mêmes règles que le bot (profils.py,
# crud.py), qui préviennent la personne concernée.

PROVIDER_ACTIONS = ("verify", "reject", "suspend", "unsuspend")
# Contrôles de la pièce d'identité, tous cochés avant d'activer.
# L'identité (pièce + vidéo) est contrôlée à part par un vérificateur
# (backend/app/identite.py) et exigée par profils.verify_provider. Activer un
# prestataire, c'est contrôler son profil de métier.
PROVIDER_CHECKS = ("profile_reviewed",)
MISSION_LIST_STATUSES = ("pending", "quoted", "accepted", "in_progress", "awaiting_confirmation", "completed", "disputed")


def _file_ref(db: Session, file_id: str | None) -> dict | None:
    """Un fichier gardé par NexisHub se lit dans la console ; une photo
    reçue par Telegram reste dans le bot."""
    if not file_id:
        return None
    if len(file_id) == 32 and db.get(StoredFile, file_id) is not None:
        return {"id": file_id}
    return {"telegram": True}


def _service_name(db: Session, key: str | None) -> str | None:
    if key is None:
        return None
    service = db.get(Service, key)
    return profils.service_label(service, "fr") if service is not None else key


def provider_view(db: Session, provider: ProviderProfile) -> dict[str, Any]:
    account_id = provider.account_id
    return {
        "account_id": account_id,
        "full_name": provider.full_name,
        "phone": provider.phone_number,
        "status": provider.status,
        "verified": profils.is_verified(provider),
        "suspended": provider.is_suspended,
        "badge": provider.badge,
        "services": [_service_name(db, key) for key in profils.provider_services(db, account_id)],
        "pending_services": [_service_name(db, key) for key in profils.pending_addition_keys(db, account_id)],
        "communes": profils.provider_communes(db, account_id),
        "total_missions": provider.total_missions,
        "average_rating": provider.average_rating,
        "total_reviews": provider.total_reviews,
        "created_at": iso(provider.created_at),
        "identity": identity_summary(db, account_id),
        "photo": photo_summary(db, account_id),
        "files": {
            "portfolio": [ref for ref in (_file_ref(db, file_id) for file_id in provider.portfolio_file_ids or []) if ref],
        },
    }


def identity_summary(db: Session, account_id: int) -> dict[str, Any]:
    """Où en est l'identité de la personne, sans ses fichiers : ils
    s'ouvrent seulement dans la page « Identités », réservée aux
    vérificateurs, où chaque ouverture est journalisée."""
    latest = identite.latest_submission(db, account_id)
    return {
        "verified": identite.personne_verifiee(db, account_id),
        "status": None if latest is None else latest.status,
        "submission_id": None if latest is None else latest.id,
        "reference": None if latest is None else f"ID-{latest.id:05d}",
        "decided_at": None if latest is None else iso(latest.decided_at),
        "decided_by": None if latest is None else person_name(db, latest.decided_by_account_id),
    }


def photo_summary(db: Session, account_id: int) -> dict[str, Any]:
    """La photo de profil que voient les clients (acceptée), et celle qui
    attend la revue d'un vérificateur, par leur seul numéro : le fichier
    s'ouvre dans la page « Identités »."""
    accepted = photos_profil.verified(db, account_id)
    waiting = photos_profil.pending_of(db, account_id)
    return {
        "verified": accepted is not None,
        "photo_id": None if accepted is None else accepted.id,
        "decided_at": None if accepted is None else iso(accepted.decided_at),
        "decided_by": None if accepted is None else person_name(db, accepted.decided_by_account_id),
        "pending_id": None if waiting is None else waiting.id,
        "pending_reference": None if waiting is None else f"PH-{waiting.id:05d}",
    }


def providers(db: Session, status: str | None, limit: int) -> list[ProviderProfile]:
    return profils.admin_providers(db, status=status, limit=limit)


def service_addition_view(db: Session, addition: ProviderServiceAddition) -> dict[str, Any]:
    provider = profils.provider_profile(db, addition.account_id)
    previous = profils.previous_rejection(db, addition)
    return {
        "id": addition.id,
        "service": _service_name(db, addition.service_key),
        "description": addition.description,
        "status": addition.status,
        "photo_ids": [photo.id for photo in fichiers.photos_of_addition(db, addition.id)],
        "provider_name": provider.full_name if provider is not None else None,
        "provider_services": [_service_name(db, key) for key in profils.provider_services(db, addition.account_id)],
        "previous_rejection_note": previous.admin_note if previous is not None else None,
        "created_at": iso(addition.created_at),
    }


def client_request_view(db: Session, request: ClientServiceRequest) -> dict[str, Any]:
    return {
        "id": request.id,
        "reference": f"BES-{request.id:04d}",
        "description": request.description,
        "service": _service_name(db, request.service_key),
        "requested_specialty": request.requested_specialty,
        "status": request.status,
        "client_name": person_name(db, request.account_id),
        "created_at": iso(request.created_at),
    }


def service_request_view(db: Session, request: ProviderServiceRequest) -> dict[str, Any]:
    return {
        "id": request.id,
        "service_name": request.service_name,
        "description": request.description,
        "status": request.status,
        "provider_name": person_name(db, request.provider_account_id),
        "created_at": iso(request.created_at),
    }


def mission_list_view(db: Session, mission: BotMission) -> dict[str, Any]:
    return {
        **mission_view(mission),
        "service_name": _service_name(db, mission.service),
        "client_name": person_name(db, mission.client_account_id),
        "provider_name": person_name(db, mission.provider_account_id),
    }


def client_view(db: Session, client: ClientProfile) -> dict[str, Any]:
    balances = ledger.wallet_balances(db, client.account_id)
    return {
        "account_id": client.account_id,
        "name": " ".join(part for part in (client.first_name, client.last_name) if part),
        "phone": client.phone_number,
        "commune": client.commune,
        "created_at": iso(client.created_at),
        "total_missions": db.query(BotMission).filter(BotMission.client_account_id == client.account_id).count(),
        "wallet": {currency: str(amount) for currency, amount in balances.items()},
    }


def team_summary(db: Session) -> dict[str, int]:
    """Ce qui attend l'équipe, hors argent."""
    return {
        "providers": db.query(ProviderProfile).filter(ProviderProfile.status == "pending_verification").count(),
        "service_additions": profils.pending_service_addition_count(db),
        "client_requests": crud.pending_client_request_count(db),
        "service_requests": crud.pending_service_request_count(db),
        "identities": identite.pending_count(db),
        "profile_photos": photos_profil.pending_count(db),
        "organizations": organisations.pending_count(db),
    }


def decide_provider(db: Session, account_id: int, action: str, checks: dict | None) -> ProviderProfile:
    """Décision sur un prestataire. Activer exige le contrôle du profil coché
    par l'admin, et une identité acceptée (vérifiée par profils)."""
    if action not in PROVIDER_ACTIONS:
        raise DecisionRefused("invalid_request", 422)
    if profils.provider_profile(db, account_id) is None:
        raise DecisionRefused("provider_not_found", 404)
    if action == "verify" and not all((checks or {}).get(name) is True for name in PROVIDER_CHECKS):
        raise DecisionRefused("checks_required", 422)
    try:
        if action == "verify":
            provider = profils.verify_provider(db, account_id)
        elif action == "reject":
            provider = profils.reject_provider(db, account_id)
        else:
            provider = profils.set_suspended(db, account_id, action == "suspend")
        db.commit()
    except profils.ProfileRefused as refusal:
        db.rollback()
        raise DecisionRefused(refusal.code, getattr(refusal, "http_status", 409)) from refusal
    return provider


def _note(note) -> str:
    if note is None:
        return ""
    if not isinstance(note, str):
        raise DecisionRefused("invalid_request", 422)
    return note.strip()[:500]


def decide_service_addition(db: Session, addition_id: int, approve: bool, note, admin_account_id: int) -> ProviderServiceAddition:
    try:
        addition, _ = profils.decide_service_addition(db, addition_id, approve, admin_account_id, _note(note) or None)
        db.commit()
    except profils.ProfileRefused as refusal:
        db.rollback()
        raise DecisionRefused(refusal.code, getattr(refusal, "http_status", 409)) from refusal
    return addition


def decide_client_request(db: Session, request_id: int, accept: bool, note) -> ClientServiceRequest:
    try:
        return crud.decide_client_request(db, request_id, "accepted" if accept else "rejected", _note(note))
    except crud.MissionRefused as refusal:
        db.rollback()
        raise DecisionRefused(refusal.code, refusal.http_status) from refusal


def decide_service_request(db: Session, request_id: int, accept: bool, note) -> ProviderServiceRequest:
    try:
        request = crud.update_service_request_status(db, request_id, "accepted" if accept else "rejected", _note(note))
    except ValueError as error:
        db.rollback()
        raise DecisionRefused(str(error), 409 if str(error) == "already_reviewed" else 400) from error
    if request is None:
        raise DecisionRefused("service_request_not_found", 404)
    return request
