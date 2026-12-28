"""Paiements et retraits Mobile Money réels (CONCEPTION_MOBILE_MONEY.md).

Deux temps, toujours : une demande (intention de paiement, retrait), puis la
confirmation de l'agrégateur, qui seule déplace l'argent dans le registre
(`backend/app/ledger.py`). Un webhook ne fait jamais foi seul : le statut est
toujours relu auprès de l'agrégateur (`refresh_intent`, `refresh_payout`).

Règles de Ben : frais d'encaissement à la charge de Nexis Hub ; frais de
retrait au prix coûtant à la charge du prestataire, avec un minimum ;
retraits validés par l'admin, automatiques seulement sous un plafond ; un
remboursement ne se retire qu'après vérification admin.
"""

import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import destinations, evenements, interrupteurs, ledger
from backend.app.ledger import CENT, ZERO, MoneyError, to_money
from backend.app.models import BotMission, NexisAccount, PaymentIntent, Payout
from backend.app.payment_gateway import FAILED, NOT_FOUND, PENDING, SUCCEEDED, GatewayUnavailable, get_gateway

OPERATORS = {"mpesa", "airtel", "orange"}
OPEN_INTENT = ("created", "pending")
# Une intention expirée peut encore être confirmée en retard par
# l'agrégateur : elle reste relue, et l'argent n'est jamais ignoré.
REFRESHABLE_INTENT = OPEN_INTENT + ("expired",)
# Une intention en échec n'est jamais rouverte, mais un paiement que
# l'agrégateur confirme quand même (webhook tardif) n'est jamais ignoré.
CONFIRMABLE_INTENT = REFRESHABLE_INTENT + ("failed",)
INTENT_LIFETIME = timedelta(minutes=15)
PHONE_RE = re.compile(r"^\+243\d{9}$")
# Un versement que l'agrégateur ne connaît pas n'est renvoyé qu'après ce délai
# depuis le dernier envoi (une demande encore en route ne doit jamais être
# doublée), et au plus MAX_PAYOUT_SENDS fois en tout : au-delà, l'admin
# vérifie avec l'agrégateur (rapport de rapprochement, `payout_stuck`).
PAYOUT_RESEND_AFTER = timedelta(minutes=5)
MAX_PAYOUT_SENDS = 3


def new_reference(prefix: str) -> str:
    """Notre référence d'encaissement (`NXI…`) ou de versement (`NXO…`) :
    aléatoire (128 bits), donc unique entre la production, le test et les
    postes de développement qui partageraient un même compte marchand.
    Lettres et chiffres seulement, 35 caractères."""
    return f"{prefix}{uuid.uuid4().hex.upper()}"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _setting(name: str, currency: str, default: str) -> Decimal:
    """Réglages par devise, ex. PAYOUT_MINIMUM_USD. À fixer avec les tarifs
    PayOut de FlexPaie ; valeurs par défaut prudentes."""
    return to_money(os.getenv(f"{name}_{currency}", default))


def payout_fee(amount: Decimal, currency: str) -> Decimal:
    rate = Decimal(os.getenv("PAYOUT_FEE_RATE", "0"))
    fixed = _setting("PAYOUT_FEE_FIXED", currency, "0")
    return ((amount * rate).quantize(CENT, rounding=ROUND_HALF_UP) + fixed)


def check_phone_and_operator(phone: str, operator: str) -> None:
    if operator not in OPERATORS:
        raise MoneyError("invalid_operator", 400)
    if not PHONE_RE.match(phone or ""):
        raise MoneyError("invalid_phone", 400)


# --- Encaissement -----------------------------------------------------------------


def _fund_diagnostic_intent(db: Session, intent: PaymentIntent, method: str, reference: str | None) -> None:
    """L'argent d'une offre de diagnostic est arrivé : l'offre est choisie et
    payée dans la transaction courante (sans valider). Offre plus choisissable
    (expirée, autre offre choisie, mission close) : `MoneyError`, l'appelant
    met l'argent au portefeuille du client."""
    diagnostic = _diagnostic()
    request = intent.funding_request or {}
    try:
        offer = diagnostic.decide_accept_offer(
            db, intent.offer_id, request["client_account_id"], method=method, reference=reference
        )
    except diagnostic.DiagnosticRefused as refusal:
        raise MoneyError(refusal.code, refusal.http_status) from refusal
    if offer is None:
        raise MoneyError("diagnostic_offer_not_found", 404)


def _funding_parties(intent: PaymentIntent) -> dict:
    """Client et devis d'une intention : le reste est relu dans le backend au
    moment du paiement. Une intention d'avant le paiement sur devis (montant
    fourni par le canal) n'a pas de devis : refus, jamais d'interprétation."""
    request = intent.funding_request or {}
    if "quote_id" not in request:
        raise MoneyError("intent_without_quote")
    return {"client_account_id": request["client_account_id"], "quote_id": request["quote_id"]}


def create_intent(
    db: Session, mission_id: int, *, phone: str, operator: str, client_account_id: int, quote_id: int, also=None
) -> PaymentIntent:
    """Ouvre (ou renvoie) l'intention de paiement de la mission et demande à
    l'agrégateur d'envoyer la demande sur le téléphone du client.

    Le montant est celui du devis accepté, lu dans le backend
    (`ledger.funding_terms`). `funding_request` garde le client, le devis et
    son prestataire ; `ledger.fund_mission` relit le devis quand l'argent
    arrive.

    `also(intent)` : écriture validée avec l'intention, avant tout appel à
    l'agrégateur (la clé d'idempotence du message WhatsApp, qui désigne alors
    cette intention). Appelée aussi quand l'intention ouverte existait déjà."""
    remember = also or (lambda intent: None)
    check_phone_and_operator(phone, operator)
    terms = ledger.funding_terms(db, mission_id, quote_id, client_account_id)
    mission = terms["mission"]
    currency = terms["currency"]
    amount = ledger.payment_amounts(terms["amount"], terms["urgent"])["total"]
    if terms["provider_account_id"] == client_account_id:
        raise MoneyError("provider_is_client", mission=mission)
    ledger.require_provider_profile(db, mission, terms["provider_account_id"])
    if ledger.mission_operation(db, mission_id, ledger.FUNDING) is not None:
        raise MoneyError("already_paid", mission=mission)
    if mission.status not in ledger.FUNDABLE_STATUSES or mission.payment_status not in (None, "unpaid"):
        raise MoneyError("invalid_state", mission=mission)
    funding_request = {
        "client_account_id": client_account_id,
        "quote_id": terms["quote_id"],
        "provider_account_id": terms["provider_account_id"],
    }
    return _open_and_send(
        db, mission, client_account_id=client_account_id, amount=amount, currency=currency,
        funding_request=funding_request, phone=phone, operator=operator, remember=remember,
    )


def _diagnostic():
    """Règles du diagnostic (backend/app/diagnostic.py). Import tardif."""
    from backend.app import diagnostic

    return diagnostic


def create_diagnostic_intent(
    db: Session, offer_id: int, *, phone: str, operator: str, client_account_id: int, also=None
) -> PaymentIntent | None:
    """Paiement Mobile Money d'une offre de diagnostic payante. Le montant et
    la devise sont ceux de l'offre enregistrée. L'offre n'est choisie qu'à
    l'arrivée de l'argent (`_apply_collection_result`) ; si elle ne peut plus
    l'être alors, l'argent va au portefeuille du client. None : offre
    inconnue de ce client."""
    remember = also or (lambda intent: None)
    check_phone_and_operator(phone, operator)
    diagnostic = _diagnostic()
    try:
        found = diagnostic.payable_offer(db, offer_id, client_account_id)
    except diagnostic.DiagnosticRefused as refusal:
        raise MoneyError(refusal.code, refusal.http_status) from refusal
    if found is None:
        return None
    offer, mission = found
    return _open_and_send(
        db, mission, client_account_id=client_account_id, amount=to_money(offer.fee), currency=offer.currency,
        funding_request={"client_account_id": client_account_id, "offer_id": offer.id},
        phone=phone, operator=operator, remember=remember, purpose="diagnostic", offer_id=offer.id,
    )


def _open_and_send(
    db: Session,
    mission,
    *,
    client_account_id: int,
    amount: Decimal,
    currency: str,
    funding_request: dict,
    phone: str,
    operator: str,
    remember,
    purpose: str = "mission",
    offer_id: int | None = None,
) -> PaymentIntent:
    """Ouvre (ou renvoie) l'intention ouverte de la mission, verrouillée par
    l'appelant, et demande le paiement à l'agrégateur. Une intention déjà
    ouverte pour autre chose (devis, autre offre) : refus."""
    mission_id = mission.mission_id
    existing = _open_intent(db, mission_id)
    if existing is not None and (existing.purpose != purpose or existing.offer_id != offer_id):
        raise MoneyError("payment_in_progress", mission=mission)
    if existing is not None:
        remember(existing)
        db.commit()
        return existing
    if not interrupteurs.is_open(db, interrupteurs.COLLECTIONS):
        # Encaissements coupés par un admin : aucune nouvelle demande ne part.
        raise MoneyError("payments_paused", 503, mission)
    intent = PaymentIntent(
        reference=new_reference("NXI"),
        mission_id=mission_id,
        account_id=client_account_id,
        gateway=get_gateway().name,
        operator=operator,
        phone=phone,
        amount=amount,
        currency=currency,
        funding_request=funding_request,
        purpose=purpose,
        offer_id=offer_id,
        status="created",
        expires_at=_utcnow() + INTENT_LIFETIME,
    )
    db.add(intent)
    try:
        db.flush()
        remember(intent)
        db.commit()
    except IntegrityError:
        # Deux clics simultanés : l'index « une intention ouverte par mission »
        # en a refusé une ; on renvoie celle qui a gagné.
        db.rollback()
        existing = _open_intent(db, mission_id)
        if existing is None:
            raise
        if existing.purpose != purpose or existing.offer_id != offer_id:
            raise MoneyError("payment_in_progress", mission=db.get(BotMission, mission_id))
        remember(existing)
        db.commit()
        return existing

    try:
        result = get_gateway().request_collection(intent)
    except GatewayUnavailable:
        # Pas de réponse : l'agrégateur a peut-être reçu la demande, et le
        # téléphone du client sonne peut-être déjà. On ne conclut rien.
        # L'intention reste « created », donc ouverte : aucune autre tentative
        # ne peut doubler le débit. La vérification de secours la relit par
        # notre référence ; inconnue de l'agrégateur, elle passe en échec et
        # le client peut réessayer.
        return db.get(PaymentIntent, intent.id)
    return _apply_collection_result(db, intent, result)


def _open_intent(db: Session, mission_id: int) -> PaymentIntent | None:
    return (
        db.query(PaymentIntent)
        .filter(PaymentIntent.mission_id == mission_id, PaymentIntent.status.in_(OPEN_INTENT))
        .one_or_none()
    )


# Une intention « created » plus vieille que ce délai n'a jamais reçu la réponse
# de l'agrégateur (backend arrêté entre son enregistrement et l'appel). Le délai
# laisse finir une demande encore en cours.
STALLED_CREATED_AFTER = timedelta(minutes=2)
UNKNOWN_AT_GATEWAY = "unknown_at_gateway"
LATE_CONFIRMATION_WINDOW = timedelta(hours=24)


def intents_to_refresh(db: Session, now: datetime) -> list[int]:
    """Intentions à relire chez l'agrégateur par la vérification de secours :
    en attente ; restées « created » (sinon elles bloquaient la mission, une
    seule intention ouverte, et un paiement reçu entre-temps n'arrivait jamais
    au registre) ; expirées depuis moins de 24 h, car un paiement confirmé en
    retard n'est jamais ignoré."""
    rows = (
        db.query(PaymentIntent.id)
        .filter(
            (PaymentIntent.status == "pending")
            | ((PaymentIntent.status == "created") & (PaymentIntent.created_at < now - STALLED_CREATED_AFTER))
            | ((PaymentIntent.status == "expired") & (PaymentIntent.expires_at > now - LATE_CONFIRMATION_WINDOW))
        )
        .order_by(PaymentIntent.id)
        .all()
    )
    return [intent_id for (intent_id,) in rows]


def refresh_intent(db: Session, intent_id: int) -> PaymentIntent:
    """Relit le statut auprès de l'agrégateur (webhook reçu, ou vérification
    de secours) et en tire les conséquences.

    Une intention en échec est relue aussi (webhook tardif) : elle n'est
    jamais rouverte, mais un paiement que l'agrégateur confirme quand même
    n'est jamais ignoré (mission payée, ou argent au wallet du client)."""
    intent = db.get(PaymentIntent, intent_id, with_for_update=True)
    if intent is None:
        raise MoneyError("intent_not_found", 404)
    if intent.status not in CONFIRMABLE_INTENT:
        db.commit()  # rien écrit : libère le verrou
        return intent
    try:
        result = get_gateway().collection_status(intent)
    except GatewayUnavailable:
        db.rollback()
        return db.get(PaymentIntent, intent_id)
    if intent.status == "failed" and result.status != SUCCEEDED:
        db.commit()
        return intent
    return _apply_collection_result(db, intent, result)


def _apply_collection_result(db: Session, intent: PaymentIntent, result) -> PaymentIntent:
    intent_id = intent.id
    now = _utcnow()
    if result.reference and not intent.gateway_reference:
        intent.gateway_reference = result.reference
    if result.status == NOT_FOUND:
        if intent.status == "created":
            # Jamais parvenue à l'agrégateur : le client n'a rien pu valider.
            # Le délai laisse arriver une demande encore en route.
            if intent.created_at < now - STALLED_CREATED_AFTER:
                intent.status, intent.failure_reason, intent.updated_at = "failed", "never_reached_gateway", now
                evenements.payment_intent_closed(db, intent)
        else:
            # L'agrégateur avait accusé réception et ne la connaît plus :
            # incohérence de son côté, jamais un échec du nôtre. Rien ne bouge ;
            # le rapprochement la signale à l'admin (`intent_unknown_at_gateway`).
            intent.failure_reason, intent.updated_at = UNKNOWN_AT_GATEWAY, now
        db.commit()
        return intent
    if result.status == PENDING:
        if intent.status != "expired":
            intent.status = "expired" if now > intent.expires_at else "pending"
            if intent.status == "expired":
                evenements.payment_intent_closed(db, intent)
        intent.updated_at = now
        db.commit()
        return intent
    if result.status == FAILED:
        intent.status, intent.failure_reason, intent.updated_at = "failed", (result.reason or "refused")[:255], now
        evenements.payment_intent_closed(db, intent)
        db.commit()
        return intent
    if result.status != SUCCEEDED:
        raise RuntimeError(f"Statut d'agrégateur inconnu : {result.status}")

    if to_money(result.amount) != to_money(intent.amount) or result.currency != intent.currency:
        # Jamais de paiement de mission sur un montant différent : l'admin tranche.
        intent.status, intent.failure_reason, intent.updated_at = "mismatch", f"reçu {result.amount} {result.currency}", now
        intent.received_amount = to_money(result.amount) if result.amount is not None else None
        intent.received_currency = (result.currency or "")[:3] or None
        evenements.payment_intent_closed(db, intent)
        db.commit()
        return intent

    fee = to_money(result.fee or ZERO)
    reference = intent.gateway_reference

    def also(mission):
        intent.status, intent.updated_at = "succeeded", now
        ledger.record_collection_fee(db, mission_id=intent.mission_id, currency=intent.currency, fee=fee, reference=reference)
        evenements.payment_confirmed(db, intent, mission)

    try:
        if intent.purpose == "diagnostic":
            _fund_diagnostic_intent(db, intent, "mobile_money", reference)
            also(db.get(BotMission, intent.mission_id))
            db.commit()
        else:
            ledger.fund_mission(
                db, intent.mission_id, method="mobile_money", reference=reference, also=also, **_funding_parties(intent)
            )
    except MoneyError as error:
        if error.code in ("invalid_amount", "invalid_currency", "invalid_method"):
            raise
        # Argent bien reçu, mais la mission est déjà payée (confirmation en
        # retard, autre intention) ou ne peut plus l'être : il n'est jamais
        # perdu, il va au wallet du client.
        db.rollback()
        intent = db.get(PaymentIntent, intent_id, with_for_update=True)
        if intent.status not in CONFIRMABLE_INTENT:
            return intent
        ledger.record_overpayment(
            db, account_id=intent.account_id, currency=intent.currency, amount=intent.amount, reference=reference, mission_id=intent.mission_id
        )
        ledger.record_collection_fee(db, mission_id=intent.mission_id, currency=intent.currency, fee=fee, reference=reference)
        intent.status, intent.failure_reason, intent.updated_at = "overpaid", error.code, now
        evenements.payment_intent_closed(db, intent)
        db.commit()
    return db.get(PaymentIntent, intent_id)


# --- Montant reçu différent : décision de l'admin ----------------------------------

# Décision -> statut final de l'intention.
MISMATCH_DECISIONS = {"credit_wallet": "mismatch_credited", "pay_mission": "mismatch_paid"}


def list_mismatches(db: Session, limit: int = 20) -> list[PaymentIntent]:
    return (
        db.query(PaymentIntent)
        .filter(PaymentIntent.status == "mismatch")
        .order_by(PaymentIntent.id)
        .limit(min(limit, 50))
        .all()
    )


def resolve_mismatch(
    db: Session,
    intent_id: int,
    admin_telegram_id: int | None,
    decision: str,
    *,
    admin_account_id: int | None = None,
) -> tuple[PaymentIntent, bool]:
    """L'agrégateur a encaissé un montant différent de la demande : l'argent
    est chez lui, hors registre. L'admin décide, en une transaction :

    - `credit_wallet` : le montant reçu va au wallet du client ;
    - `pay_mission` : même crédit, puis la mission est payée depuis ce wallet
      au montant du devis (seulement dans la même devise et si le reçu suffit) ;
      le surplus reste au wallet.

    Le montant reçu est toujours relu chez l'agrégateur au moment de décider,
    jamais repris d'une ancienne réponse ; agrégateur injoignable ou paiement
    non confirmé = rien ne bouge. Rejouer la même décision ne crédite jamais
    deux fois (intention verrouillée, statut final).

    Renvoie l'intention et si cet appel a réglé le paiement (False pour un
    rejeu : le client n'est prévenu qu'une fois)."""
    try:
        admin_account_id = _deciding_admin(db, admin_account_id, admin_telegram_id)
        return _resolve_mismatch(db, intent_id, admin_account_id, admin_telegram_id, decision)
    except Exception:
        # Tout refus ou panne annule l'ensemble et libère le verrou.
        db.rollback()
        raise


def _resolve_mismatch(
    db: Session, intent_id: int, admin_account_id: int, admin_telegram_id: int | None, decision: str
) -> tuple[PaymentIntent, bool]:
    if decision not in MISMATCH_DECISIONS:
        raise MoneyError("invalid_decision", 400)
    intent = db.get(PaymentIntent, intent_id, with_for_update=True)
    if intent is None:
        raise MoneyError("intent_not_found", 404)
    if intent.status in MISMATCH_DECISIONS.values():
        if intent.status == MISMATCH_DECISIONS[decision]:
            db.commit()  # rien écrit : libère le verrou
            return intent, False
        raise MoneyError("already_resolved")
    if intent.status != "mismatch":
        raise MoneyError("invalid_state")

    try:
        result = get_gateway().collection_status(intent)
    except GatewayUnavailable:
        raise MoneyError("gateway_unavailable", 503)
    if result.status != SUCCEEDED:
        raise MoneyError("gateway_not_confirmed")
    if result.amount is None or result.currency not in ledger.CURRENCIES or to_money(result.amount) <= ZERO:
        # Montant ou devise que le registre ne sait pas porter : à régler
        # avec l'agrégateur, jamais deviné ici.
        raise MoneyError("invalid_received_amount")
    if intent.gateway_reference and result.reference and result.reference != intent.gateway_reference:
        raise MoneyError("reference_mismatch")
    if not (intent.gateway_reference or result.reference):
        # Sans référence, l'argent entrerait au registre sans lien avec
        # l'agrégateur : ni rapprochement, ni preuve. À voir avec lui.
        raise MoneyError("missing_reference")

    received, currency = to_money(result.amount), result.currency
    intent.gateway_reference = reference = intent.gateway_reference or result.reference
    now = _utcnow()
    if decision == "pay_mission" and (currency != intent.currency or received < to_money(intent.amount)):
        raise MoneyError("received_amount_too_low")

    intent.received_amount, intent.received_currency = received, currency
    intent.resolved_by_account_id, intent.resolved_by_telegram_id = admin_account_id, admin_telegram_id
    intent.resolved_at, intent.updated_at = now, now
    intent.status = MISMATCH_DECISIONS[decision]
    ledger.record_mismatch_credit(
        db, account_id=intent.account_id, currency=currency, amount=received, reference=reference,
        mission_id=intent.mission_id, admin_account_id=admin_account_id, admin_telegram_id=admin_telegram_id,
    )
    ledger.record_collection_fee(db, mission_id=intent.mission_id, currency=currency, fee=result.fee or ZERO, reference=reference)
    # Le client apprend la décision dans la même transaction (avec le
    # paiement de la mission, que `fund_mission` valide, pour `pay_mission`).
    evenements.mismatch_resolved(db, intent)
    if decision == "credit_wallet":
        db.commit()
        return db.get(PaymentIntent, intent_id), True

    # Le solde du wallet est relu par `fund_mission` : écritures envoyées
    # d'abord, validées ensemble avec le paiement (ou annulées avec lui).
    db.flush()
    if intent.purpose == "diagnostic":
        _fund_diagnostic_intent(db, intent, "wallet", reference)
        db.commit()
    else:
        ledger.fund_mission(db, intent.mission_id, method="wallet", reference=reference, **_funding_parties(intent))
    intent = db.get(PaymentIntent, intent_id)
    if intent.status != "mismatch_paid":
        # `fund_mission` n'a rien validé (rejeu concurrent impossible sous le
        # verrou de l'intention) : on ne laisse jamais un état à moitié écrit.
        raise RuntimeError(f"Intention {intent_id} : paiement de la mission non validé")
    return intent, True


# --- Retraits ---------------------------------------------------------------------


def request_payout(db: Session, *, account_id: int, amount, currency: str, destination_id: int) -> Payout:
    """Bloque le montant et crée le retrait vers un numéro enregistré du
    compte (`destinations.usable_destination`). Il part tout de suite
    seulement s'il ne demande aucune vérification (sous le plafond, aucun
    fonds de remboursement) ; sinon il attend l'admin."""
    if not interrupteurs.is_open(db, interrupteurs.PAYOUTS):
        # Versements coupés : rien n'est bloqué ni demandé.
        raise MoneyError("payouts_paused", 503)
    if currency not in ledger.CURRENCIES:
        raise MoneyError("invalid_currency", 400)
    amount = to_money(amount)
    if amount <= ZERO:
        raise MoneyError("invalid_amount", 400)
    if amount < _setting("PAYOUT_MINIMUM", currency, "5" if currency == "USD" else "10000"):
        raise MoneyError("below_minimum")
    fee = payout_fee(amount, currency)
    if fee >= amount:
        raise MoneyError("below_minimum")
    # Verrou sur le compte AVANT de décider s'il faut l'admin : sinon deux
    # retraits simultanés lisent la même part « sans vérification » et
    # sortent ensemble l'argent d'un remboursement sans validation.
    db.get(NexisAccount, account_id, with_for_update=True)
    destination = destinations.usable_destination(db, account_id=account_id, destination_id=destination_id)
    review = None
    if amount > ledger.withdrawable_without_review(db, account_id, currency):
        review = "refund_funds"
    elif amount > _setting("PAYOUT_AUTO_LIMIT", currency, "0"):
        review = "above_auto_limit"

    payout = Payout(
        reference=new_reference("NXO"),
        account_id=account_id,
        # Identité de canal du demandeur, pour l'audit et les messages Telegram.
        requested_by_telegram_id=ledger.telegram_id_of(db, account_id),
        gateway=get_gateway().name,
        destination_id=destination.id,
        operator=destination.operator,
        phone=destination.phone,
        amount=amount,
        fee=fee,
        currency=currency,
        status="awaiting_approval" if review else "processing",
        needs_review_reason=review,
    )
    db.add(payout)
    db.flush()
    ledger.hold_payout(db, payout)
    db.commit()
    if review is None:
        # La personne qui demande voit la réponse à l'écran : pas de message
        # en plus pour ce premier envoi.
        return _send_payout(db, payout.id, notify=False)
    return payout


def _deciding_admin(db: Session, admin_account_id: int | None, admin_telegram_id: int | None) -> int:
    """Compte de l'admin qui décide : donné par l'application, ou retrouvé
    depuis son identifiant Telegram quand la décision vient du bot. Le rôle
    admin est vérifié par l'API avant l'appel."""
    if admin_account_id is None and admin_telegram_id is not None:
        admin_account_id = ledger.account_id_for(db, ledger.TELEGRAM, admin_telegram_id)
    if admin_account_id is None:
        raise MoneyError("not_admin", 403)
    return admin_account_id


def approve_payout(
    db: Session, payout_id: int, admin_telegram_id: int | None = None, *, admin_account_id: int | None = None
) -> Payout:
    admin_account_id = _deciding_admin(db, admin_account_id, admin_telegram_id)
    payout = db.get(Payout, payout_id, with_for_update=True)
    if payout is None:
        raise MoneyError("payout_not_found", 404)
    if payout.status != "awaiting_approval":
        if payout.status in ("processing", "succeeded") and payout.decided_by_account_id == admin_account_id:
            return payout  # double clic
        raise MoneyError("invalid_state")
    if payout.account_id == admin_account_id:
        # Personne ne valide son propre retrait : un autre admin le fait. Le
        # retrait reste en attente, l'argent bloqué (rien ne part).
        raise MoneyError("own_payout", 403)
    if not interrupteurs.is_open(db, interrupteurs.PAYOUTS):
        # Versements coupés : le retrait reste à valider, l'argent bloqué.
        raise MoneyError("payouts_paused", 503)
    payout.status, payout.updated_at = "processing", _utcnow()
    payout.decided_by_account_id, payout.decided_by_telegram_id = admin_account_id, admin_telegram_id
    # La personne apprend que son retrait est validé et part.
    evenements.payout_changed(db, payout)
    db.commit()
    return _send_payout(db, payout_id)


def reject_payout(
    db: Session,
    payout_id: int,
    admin_telegram_id: int | None = None,
    reason: str = "",
    *,
    admin_account_id: int | None = None,
) -> Payout:
    admin_account_id = _deciding_admin(db, admin_account_id, admin_telegram_id)
    payout = db.get(Payout, payout_id, with_for_update=True)
    if payout is None:
        raise MoneyError("payout_not_found", 404)
    if payout.status == "rejected":
        return payout
    if payout.status != "awaiting_approval":
        raise MoneyError("invalid_state")
    ledger.release_payout(db, payout, "payout_rejected")
    payout.status = "rejected"
    payout.decided_by_account_id, payout.decided_by_telegram_id = admin_account_id, admin_telegram_id
    payout.failure_reason, payout.updated_at = (reason or "")[:255] or None, _utcnow()
    evenements.payout_changed(db, payout)
    db.commit()
    return payout


def _send_payout(db: Session, payout_id: int, *, resend: bool = False, notify: bool = True) -> Payout:
    """Envoie l'ordre de versement, verrou du retrait tenu pendant l'appel.

    Premier envoi (`resend=False`) : seulement s'il n'est jamais parti, pour
    qu'un double appel n'envoie jamais deux ordres. Renvoi : seulement depuis
    `refresh_payout`, quand l'agrégateur dit ne pas connaître notre
    référence ; c'est toujours la même référence, que l'agrégateur refuse en
    double.

    Versements coupés (`interrupteurs`) : rien ne part, l'argent reste bloqué.
    Un retrait jamais envoyé part par la vérification de secours
    (`refresh_payout`, l'agrégateur ne le connaît pas) une fois rouverts."""
    payout = db.get(Payout, payout_id, with_for_update=True)
    if (
        payout.status != "processing"
        or (payout.send_count and not resend)
        or not interrupteurs.is_open(db, interrupteurs.PAYOUTS)
    ):
        db.commit()  # rien écrit : libère le verrou
        return payout
    now = _utcnow()
    payout.last_sent_at, payout.updated_at = now, now
    payout.send_count = (payout.send_count or 0) + 1
    db.flush()
    try:
        result = get_gateway().request_payout(payout)
    except GatewayUnavailable:
        # On ne sait pas si l'agrégateur a reçu l'ordre : surtout ne pas rendre
        # l'argent ni le renvoyer tout de suite. Seule l'heure d'envoi est
        # gardée ; la vérification de secours relit le statut par notre
        # référence.
        db.commit()
        return payout
    return _apply_payout_result(db, payout, result, notify=notify)


def refresh_payout(db: Session, payout_id: int) -> Payout:
    payout = db.get(Payout, payout_id, with_for_update=True)
    if payout is None:
        raise MoneyError("payout_not_found", 404)
    if payout.status != "processing":
        db.commit()  # rien écrit : libère le verrou
        return payout
    try:
        result = get_gateway().payout_status(payout)
    except GatewayUnavailable:
        db.rollback()
        return db.get(Payout, payout_id)
    if result.status == NOT_FOUND:
        # Ordre jamais parvenu (backend arrêté avant l'envoi, ou demande
        # perdue en route) : renvoyé avec la même référence, après un délai,
        # un nombre limité de fois. Jamais rendu au wallet sur ce seul motif.
        last = payout.last_sent_at or payout.updated_at
        if (payout.send_count or 0) < MAX_PAYOUT_SENDS and last < _utcnow() - PAYOUT_RESEND_AFTER:
            return _send_payout(db, payout_id, resend=True)
        db.commit()
        return payout
    return _apply_payout_result(db, payout, result)


def _apply_payout_result(db: Session, payout: Payout, result, *, notify: bool = True) -> Payout:
    if result.status not in (SUCCEEDED, FAILED, PENDING, NOT_FOUND):
        raise RuntimeError(f"Statut d'agrégateur inconnu : {result.status}")
    if result.reference and not payout.gateway_reference:
        payout.gateway_reference = result.reference
    payout.updated_at = _utcnow()
    if result.status == SUCCEEDED:
        ledger.complete_payout(db, payout, payout.gateway_reference)
        payout.status = "succeeded"
    elif result.status == FAILED:
        ledger.release_payout(db, payout, "payout_failed")
        payout.status, payout.failure_reason = "failed", (result.reason or "refused")[:255]
    if notify and payout.status in ("succeeded", "failed"):
        evenements.payout_changed(db, payout)
    db.commit()
    return payout


def withdrawable(db: Session, account_id: int, currency: str) -> dict:
    return {
        "balance": str(ledger.balance(db, ledger.WALLET, account_id, currency)),
        "without_review": str(ledger.withdrawable_without_review(db, account_id, currency)),
    }
