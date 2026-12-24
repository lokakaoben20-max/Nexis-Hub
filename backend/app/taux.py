"""Taux du dollar en francs congolais, réglé par l'équipe.

Décision de Ben du 23/12/2026 : le prix en francs d'un diagnostic payant est
le prix en dollars du prestataire multiplié par le taux réglé par l'équipe
dans la console, arrondi à la centaine de francs au-dessus. Le taux est
journalisé (`exchange_rates`, une ligne par réglage, jamais modifiée) ; le
taux en vigueur est le dernier. Sans taux réglé, aucun prix en francs n'est
proposé (le serveur ne devine jamais un taux).
"""

from datetime import datetime, timezone
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import ExchangeRate

CDF = "CDF"
# Bornes de bon sens : une faute de frappe (un zéro de trop ou de moins) est
# refusée avant d'atteindre la confirmation sur le téléphone.
MIN_RATE = Decimal("500")
MAX_RATE = Decimal("20000")
MAX_REASON_LENGTH = 255
ROUNDING = Decimal("100")


class RateRefused(Exception):
    def __init__(self, code: str, http_status: int = 422):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def checked_rate(value) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise RateRefused("rate_invalid")
    try:
        rate = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise RateRefused("rate_invalid") from None
    if not rate.is_finite() or rate != rate.quantize(Decimal("0.01")):
        raise RateRefused("rate_invalid")
    if not MIN_RATE <= rate <= MAX_RATE:
        raise RateRefused("rate_out_of_bounds")
    return rate.quantize(Decimal("0.01"))


def current(db: Session) -> ExchangeRate | None:
    return db.scalars(select(ExchangeRate).where(ExchangeRate.currency == CDF).order_by(ExchangeRate.id.desc()).limit(1)).first()


def set_rate(db: Session, rate, reason: str, admin_account_id: int) -> tuple[ExchangeRate, bool]:
    """Nouveau taux, journalisé ; le même taux que celui en vigueur n'écrit
    rien. Ne valide pas : l'appelant valide. Rend la ligne et si elle est
    nouvelle."""
    rate = checked_rate(rate)
    reason = (reason or "").strip()
    if not reason or len(reason) > MAX_REASON_LENGTH:
        raise RateRefused("invalid_request")
    latest = current(db)
    if latest is not None and latest.rate == rate:
        return latest, False
    row = ExchangeRate(currency=CDF, rate=rate, set_at=_utcnow(), set_by_account_id=admin_account_id, reason=reason)
    db.add(row)
    db.flush()
    return row, True


def in_francs(amount_usd: Decimal, rate: Decimal) -> Decimal:
    """Prix en dollars x taux, arrondi à la centaine de francs au-dessus."""
    francs = Decimal(amount_usd) * Decimal(rate)
    return ((francs / ROUNDING).to_integral_value(rounding=ROUND_CEILING) * ROUNDING).quantize(Decimal("0.01"))


def view(row: ExchangeRate | None) -> dict | None:
    if row is None:
        return None
    return {"currency": row.currency, "rate": str(row.rate), "set_at": row.set_at.isoformat(), "reason": row.reason}
