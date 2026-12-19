"""Règles du devis détaillé (conception « Devis détaillés », décisions de Ben
du 19 décembre 2026). Seule source de vérité du calcul d'un devis : les canaux
(apps, bots, Mini App) envoient des lignes, jamais un total.

- Un devis a de 1 à `MAX_LINES` lignes : une description, une quantité
  (1 par défaut) et un prix unitaire, au centime.
- Total d'une ligne = quantité × prix unitaire, arrondi au centime (demi vers
  le haut, comme le registre) ; total du devis = somme des lignes. C'est ce
  total, et lui seul, que le client paie (ledger.funding_terms).
- La commission NexisHub porte sur tout le devis, matériel compris
  (ledger.payment_amounts) ; aucune avance : tout reste bloqué jusqu'à la fin.
- Un devis est valable `VALIDITY` (72 heures) ; au-delà, il ne s'accepte plus.
- Un devis envoyé ne change jamais : le prestataire le corrige par une
  nouvelle version, `MAX_VERSIONS` au plus.

Une entrée qui ne respecte pas ces règles est refusée, jamais arrondie ni
corrigée en silence.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from backend.app import ledger

MAX_LINES = 30
MIN_DESCRIPTION = 3
MAX_DESCRIPTION = 120
MAX_QUANTITY = Decimal("100000.00")
# Le total doit tenir dans Numeric(14, 2).
MAX_TOTAL = Decimal("999999999999.99")
MAX_VERSIONS = 5
VALIDITY = timedelta(hours=72)
DEFAULT_QUANTITY = Decimal("1")


class QuoteRefused(ValueError):
    """Refus d'un devis : code stable pour le canal, et la ligne en cause
    (comptée à partir de 1) quand il y en a une."""

    def __init__(self, code: str, line: int | None = None):
        super().__init__(code)
        self.code = code
        self.line = line


@dataclass(frozen=True)
class QuoteLine:
    position: int
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


@dataclass(frozen=True)
class ComputedQuote:
    lines: tuple[QuoteLine, ...]
    total: Decimal


def _exact(value, code: str, position: int) -> Decimal:
    """Nombre décimal exact, deux décimales au plus, jamais arrondi."""
    if isinstance(value, bool) or value is None:
        raise QuoteRefused(code, position)
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise QuoteRefused(code, position) from None
    if not number.is_finite() or number <= 0:
        raise QuoteRefused(code, position)
    if number != number.quantize(ledger.CENT):
        raise QuoteRefused(code, position)
    return number.quantize(ledger.CENT)


def compute(lines) -> ComputedQuote:
    """Lignes reçues d'un canal (description, quantité facultative, prix
    unitaire) → lignes calculées et total. Refus `QuoteRefused` sinon."""
    if not lines:
        raise QuoteRefused("quote_lines_empty")
    if len(lines) > MAX_LINES:
        raise QuoteRefused("quote_too_many_lines")
    computed: list[QuoteLine] = []
    total = ledger.ZERO
    for position, line in enumerate(lines, start=1):
        description = " ".join(str(line.get("description") or "").split())
        if not MIN_DESCRIPTION <= len(description) <= MAX_DESCRIPTION:
            raise QuoteRefused("quote_line_description", position)
        raw_quantity = line.get("quantity")
        quantity = DEFAULT_QUANTITY.quantize(ledger.CENT) if raw_quantity is None else _exact(raw_quantity, "quote_line_quantity", position)
        if quantity > MAX_QUANTITY:
            raise QuoteRefused("quote_line_quantity", position)
        unit_price = _exact(line.get("unit_price"), "quote_line_price", position)
        line_total = (quantity * unit_price).quantize(ledger.CENT, rounding=ROUND_HALF_UP)
        if line_total <= ledger.ZERO:
            raise QuoteRefused("quote_line_price", position)
        total += line_total
        if total > MAX_TOTAL:
            raise QuoteRefused("quote_total_too_large")
        computed.append(QuoteLine(position, description, quantity, unit_price, line_total))
    return ComputedQuote(tuple(computed), total)


def summary(total: Decimal, urgent: bool) -> dict[str, str]:
    """Total, commission NexisHub et net du prestataire, par la règle unique
    du registre : la commission porte sur tout le devis."""
    amounts = ledger.payment_amounts(total, urgent)
    return {key: str(value) for key, value in amounts.items()}


def reference(mission_id: int, quote_number: int) -> str:
    """Numéro lisible du devis, le même pour toutes ses versions."""
    return f"NXH-{mission_id:04d}-D{quote_number}"
