"""Affichage des lignes d'un devis (lignes_devis.py), le même sur tous les
canaux : jamais de calcul, jamais une ligne retirée."""

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import lignes_devis


def _line(description, quantity="1.00", unit_price="40.00", line_total="40.00"):
    return {"description": description, "quantity": quantity, "unit_price": unit_price, "line_total": line_total}


def test_a_single_unit_shows_its_total_and_a_quantity_shows_the_product():
    text = lignes_devis.lines_text(
        [_line("Main d'œuvre"), _line("Câble", "2.50", "4.00", "10.00")], "USD", "fr", escape=lambda value: value,
    )
    assert text == "• Main d'œuvre : <b>40.00 USD</b>\n• Câble : 2.5 × 4.00 = <b>10.00 USD</b>"


def test_francs_have_no_decimals():
    text = lignes_devis.lines_text([_line("Travail", "3.00", "5000.00", "15000.00")], "CDF", "fr")
    assert text == "• Travail : 3 × 5 000 = <b>15 000 FC</b>"


def test_descriptions_are_escaped_for_the_channel():
    text = lignes_devis.lines_text([_line("<b>Pièce</b> & co")], "USD", "en")
    assert text == f"• {html.escape('<b>Pièce</b> & co')}: <b>40.00 USD</b>"


def test_whatsapp_bold():
    text = lignes_devis.lines_text([_line("Pièce")], "USD", "fr", escape=lambda value: value, bold=lignes_devis.WHATSAPP_BOLD)
    assert text == "• Pièce : *40.00 USD*"


def test_a_long_quote_keeps_every_line_in_short_form():
    lines = [_line(f"Ligne {n} " + "y" * 110, "2.00", "1.00", "2.00") for n in range(1, 31)]
    text = lignes_devis.lines_text(lines, "USD", "fr")
    rows = text.split("\n")
    assert len(rows) == 30, "aucune ligne n'est retirée"
    assert len(text) <= lignes_devis.BUDGET
    assert rows[0] == "• Ligne 1 " + "y" * 31 + "… : <b>2.00 USD</b>"
    assert "×" not in text, "forme courte : le total de chaque ligne seulement"
