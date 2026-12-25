"""Affichage des lignes d'un devis détaillé, le même partout : notifications
du backend (Telegram, WhatsApp), bot WhatsApp, bot Telegram.

Les montants arrivent déjà calculés par le serveur (backend/app/devis.py) :
ce module ne fait aucun calcul, il met en forme. USD avec 2 décimales,
francs congolais sans décimales (règle de la charte, 2026-11-07), comme
`evenements.amount_text`.

Aucune ligne n'est jamais retirée de l'affichage : si le détail complet
dépasse `BUDGET` caractères (un devis de 30 longues lignes ne tiendrait pas
dans un message Telegram), chaque ligne passe en forme courte (description
raccourcie et total de la ligne), toujours toutes présentes.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterable
from decimal import Decimal, InvalidOperation

from messages import get_message

# Place laissée au détail dans un message de 4 096 caractères (en-tête,
# total, délai et message du prestataire compris).
BUDGET = 2400
SHORT_DESCRIPTION = 40
HTML_BOLD = ("<b>", "</b>")
WHATSAPP_BOLD = ("*", "*")


def _decimal(value) -> Decimal | None:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def amount_text(amount, currency: str) -> tuple[str, str]:
    number = _decimal(amount)
    if number is None:
        return str(amount), currency
    if currency == "CDF":
        return f"{number:,.0f}".replace(",", " "), "FC"
    return f"{number:.2f}", currency


def quantity_text(quantity) -> str:
    number = _decimal(quantity)
    if number is None:
        return str(quantity)
    text = format(number.normalize(), "f")
    return text


def _is_one(quantity) -> bool:
    number = _decimal(quantity)
    return number is not None and number == 1


def _short(description: str) -> str:
    return description if len(description) <= SHORT_DESCRIPTION else description[: SHORT_DESCRIPTION - 1].rstrip() + "…"


def _line(line: dict, currency: str, lang: str, escape: Callable[[str], str], bold: tuple[str, str], short: bool) -> str:
    description = str(line.get("description") or "")
    total, shown_currency = amount_text(line.get("line_total"), currency)
    values = {
        "description": escape(_short(description) if short else description),
        "total": total,
        "currency": shown_currency,
        "b": bold[0],
        "b_end": bold[1],
    }
    if short or _is_one(line.get("quantity")):
        return get_message("quote_line_item", lang, **values)
    unit_price, _ = amount_text(line.get("unit_price"), currency)
    return get_message("quote_line_item_qty", lang, quantity=quantity_text(line.get("quantity")), unit_price=unit_price, **values)


def lines_text(
    lines: Iterable[dict],
    currency: str,
    lang: str,
    *,
    escape: Callable[[str], str] = html.escape,
    bold: tuple[str, str] = HTML_BOLD,
    budget: int = BUDGET,
) -> str:
    """Une ligne de texte par ligne de devis, dans l'ordre. `lines` : dicts
    avec description, quantity, unit_price, line_total (texte ou Decimal)."""
    lines = list(lines)
    full = "\n".join(_line(line, currency, lang, escape, bold, short=False) for line in lines)
    if len(full) <= budget:
        return full
    return "\n".join(_line(line, currency, lang, escape, bold, short=True) for line in lines)


_PDF_NAME = re.compile(r'filename="([A-Za-z0-9.-]{1,60}\.pdf)"')


def pdf_file_name(content_disposition: str | None) -> str:
    """Nom du fichier PDF donné par le serveur (« NXH-0042-D1-v2.pdf »)."""
    found = _PDF_NAME.search(content_disposition or "")
    return found.group(1) if found else "devis.pdf"
