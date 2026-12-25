# ruff: noqa: F811  (fixtures pytest importées de test_whatsapp_missions)
"""Le devis en PDF : pour le client et l'auteur seulement, figé à l'envoi,
sans commission ni identité du client."""

import re
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from backend.app import conditions, devis_pdf, ledger, profils
from backend.app.models import BotMission, BotQuote, DiagnosticOffer, MissionDiagnostic, Service
from backend.tests.test_devis_detailles import _mission, _quote, _revise, code, line
from backend.tests.test_whatsapp_channel import as_telegram, as_whatsapp
from backend.tests.test_whatsapp_missions import PROVIDER, api, backend, verified_provider  # noqa: F401

STRANGER = 99
ROOT = Path(__file__).resolve().parents[2]


def _pdf(api, quote_id, headers):
    return api.get(f"/api/bot/quotes/{quote_id}/pdf", headers=headers)


def _document(backend, quote_id, lang="fr"):
    with backend.database.SessionLocal() as db:
        return devis_pdf.document(db, db.get(BotQuote, quote_id), lang)


def test_the_client_and_the_provider_download_the_same_document(api, backend):
    quote = _quote(api, _mission(api, backend), [line(), line("Robinets", "7.50", "2")])
    with backend.database.SessionLocal() as db:
        # Même langue pour les deux : même fichier, à l'octet près.
        profils.set_language(db, db.get(BotMission, quote["mission_id"]).client_account_id, "fr")
        db.commit()
    for_provider = _pdf(api, quote["id"], as_telegram(PROVIDER))
    for_client = _pdf(api, quote["id"], as_whatsapp())
    assert for_client.status_code == 200 and for_client.content.startswith(b"%PDF-")
    assert for_client.content == for_provider.content
    assert for_client.headers["content-type"] == "application/pdf"
    assert for_client.headers["cache-control"] == "no-store"
    assert for_client.headers["content-disposition"] == f'attachment; filename="{quote["reference"]}-v1.pdf"'


def test_the_quote_does_not_exist_for_anyone_else(api, backend):
    quote = _quote(api, _mission(api, backend))
    verified_provider(api, backend, telegram_id=STRANGER)
    for headers in (as_telegram(STRANGER), as_telegram(12345), as_whatsapp("CD.2000000000000000002")):
        refused = _pdf(api, quote["id"], headers)
        assert (refused.status_code, code(refused)) == (404, "quote_not_found")
    missing = _pdf(api, 999_999, as_telegram(PROVIDER))
    assert (missing.status_code, code(missing)) == (404, "quote_not_found")


def test_a_sent_quote_never_changes_even_if_names_change(api, backend):
    quote = _quote(api, _mission(api, backend))
    before = _pdf(api, quote["id"], as_whatsapp()).content
    with backend.database.SessionLocal() as db:
        row = db.get(BotQuote, quote["id"])
        provider = profils.provider_profile(db, row.provider_account_id)
        old_name, provider.full_name = provider.full_name, "Tout Autre Nom"
        db.get(Service, db.get(BotMission, row.mission_id).service).name_fr = "Service renommé"
        db.get(BotMission, row.mission_id).commune = "Limete"
        # Une maintenance prolonge le devis, pas la date déjà écrite.
        row.valid_until += timedelta(hours=5)
        db.commit()
    assert _document(backend, quote["id"])["issuer"] == old_name
    assert _pdf(api, quote["id"], as_whatsapp()).content == before
    # Une correction envoyée ensuite porte le nouveau nom, l'ancienne non.
    revised = _revise(api, quote["id"]).json()["quote"]
    assert _document(backend, revised["id"])["issuer"] == "Tout Autre Nom"
    assert _document(backend, revised["id"])["version"] == "Version 2"
    # Remplacée ou non, la première version reste lisible à l'identique.
    assert _pdf(api, quote["id"], as_whatsapp()).content == before


def test_the_quote_keeps_the_terms_its_author_had_accepted(api, backend):
    mission_id = _mission(api, backend)
    with backend.database.SessionLocal() as db:
        provider = ledger.account_id_for(db, ledger.TELEGRAM, PROVIDER)
        for key in (conditions.CGU, conditions.PROVIDER_TERMS):
            conditions.publish_version(db, key, "v5", "Texte")
        conditions.accept(
            db, provider, conditions.PROVIDER, [{"document_key": conditions.PROVIDER_TERMS, "version": "v5"}],
            surface="telegram_bot", language="fr",
        )
        db.commit()
    quote = _quote(api, mission_id)
    with backend.database.SessionLocal() as db:
        # Seulement ce qui a vraiment été accepté : pas les CGU, publiées mais
        # jamais cochées (en vrai, la route refuse alors le devis).
        assert db.get(BotQuote, quote["id"]).document_facts["terms"] == [
            {"document_key": conditions.PROVIDER_TERMS, "version": "v5"}
        ]


def test_the_document_shows_amounts_as_everywhere_and_no_commission(api, backend):
    quote = _quote(api, _mission(api, backend), [line("Câble 2,5 mm", "3.33", "2.5"), line()])
    shown = _document(backend, quote["id"])
    assert shown["lines"] == [
        {"description": "Câble 2,5 mm", "quantity": "2.5", "unit_price": "3.33 USD", "line_total": "8.33 USD"},
        {"description": "Main d'œuvre", "quantity": "1", "unit_price": "40.00 USD", "line_total": "40.00 USD"},
    ]
    assert shown["total"] == "48.33 USD" and shown["diagnostic"] is None
    assert set(shown) == {
        "lang", "labels", "reference", "version", "issuer", "mission", "service", "commune", "sent_at", "valid_until",
        "delay", "lines", "total", "diagnostic", "message",
    }
    amounts = quote["provider_amounts"]
    assert amounts["commission"] not in str(shown) and amounts["net"] not in str(shown)


@pytest.mark.parametrize("lang", ["fr", "ln", "en"])
def test_every_language_is_complete(api, backend, lang):
    quote = _quote(api, _mission(api, backend))
    shown = _document(backend, quote["id"], lang)
    assert "Message manquant" not in str(shown) and "{" not in "".join(shown["labels"].values())
    assert devis_pdf.render(shown, datetime(2026, 12, 25)).startswith(b"%PDF-")


def test_a_paid_diagnostic_done_before_the_quote_is_recalled_outside_the_total(api, backend):
    quote = _quote(api, _mission(api, backend))
    with backend.database.SessionLocal() as db:
        row = db.get(BotQuote, quote["id"])
        offer = DiagnosticOffer(
            mission_id=row.mission_id, provider_account_id=row.provider_account_id, fee=Decimal("8"), fee_usd=Decimal("8"),
            currency="USD", status="accepted", valid_until=row.valid_until,
        )
        db.add(offer)
        db.flush()
        diagnostic = MissionDiagnostic(
            mission_id=row.mission_id, offer_id=offer.id, provider_account_id=row.provider_account_id, fee=Decimal("8"),
            currency="USD", mode="sur_place", booked_at=row.created_at, deadline_at=row.valid_until,
            started_at=row.created_at - timedelta(hours=1),
        )
        db.add(diagnostic)
        db.commit()
        shown = devis_pdf.document(db, row, "fr")
        assert "8.00 USD" in shown["diagnostic"] and shown["total"] == "40.00 USD"
        # Pas encore fait à l'envoi de ce devis : pas rappelé.
        diagnostic.started_at = row.created_at + timedelta(hours=1)
        db.commit()
        assert devis_pdf.document(db, row, "fr")["diagnostic"] is None


def test_what_a_person_writes_is_text_never_template_code(api, backend):
    hostile = '#read("/etc/passwd") $x$ *a* <b> \\ "q"'
    lines = [line(f"{hostile} {number}"[:120], "999999999.99") for number in range(30)]
    quote = _quote(api, _mission(api, backend), lines)
    shown = _document(backend, quote["id"])
    assert shown["lines"][0]["description"].startswith(hostile)
    # 30 longues lignes, un long message, des signes absents de la police :
    # le document sort quand même, sur plusieurs pages.
    shown["message"] = (hostile + " 😀 漢字 \x07\n") * 90
    content = devis_pdf.render(shown, datetime(2026, 12, 25))
    assert content.startswith(b"%PDF-")


def test_the_public_image_carries_every_root_module_the_backend_imports():
    """`Dockerfile.public` copie les modules partagés un par un : un module
    oublié empêcherait l'API de l'application de démarrer."""
    copied = set(re.findall(r"(\w+)\.py", (ROOT / "Dockerfile.public").read_text(encoding="utf-8").split("COPY backend")[1]))
    shared = {path.stem for path in ROOT.glob("*.py")}
    imported = set()
    pending = {path for path in (ROOT / "backend" / "app").glob("*.py")}
    seen = set()
    while pending:
        path = pending.pop()
        seen.add(path)
        found = set(re.findall(r"^\s*(?:import|from) (\w+)", path.read_text(encoding="utf-8"), re.M)) & shared
        imported |= found
        pending |= {ROOT / f"{name}.py" for name in found} - seen
    assert imported <= copied
