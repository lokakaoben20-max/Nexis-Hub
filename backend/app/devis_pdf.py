"""Le devis en PDF, pour le client de la mission et le prestataire du devis.

Un devis envoyé ne change jamais, son PDF non plus : il n'est fait que de
faits figés à l'envoi (`frozen_facts`, écrit avec le devis dans
`bot_quotes.document_facts`), des lignes du devis et du diagnostic déjà fait à
cet instant. Un prestataire qui change de nom, un service renommé par l'équipe
ne changent aucun PDF déjà envoyé, et le même devis donne toujours exactement
le même fichier (même langue, mêmes octets).

Le document ne montre ni commission, ni net, ni identifiant de canal, ni nom,
numéro ou adresse du client : il est le même pour les deux parties. Aucun
montant n'est calculé ici.

Mise en page : `pdf/devis.typ` (Typst). Les textes écrits par une personne
arrivent au modèle comme des données, jamais comme du code Typst.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import typst
from sqlalchemy.orm import Session

import lignes_devis
from backend.app import conditions, devis, evenements, profils
from backend.app.models import BotMission, BotQuote, BotQuoteLine, MissionDiagnostic, Service, Specialty
from messages import get_message

LANGUAGES = ("fr", "ln", "en")
TEMPLATE = Path(__file__).with_name("pdf") / "devis.typ"
# Polices de la charte, déjà embarquées avec la console d'équipe.
FONTS = Path(__file__).with_name("console_static")
# Un particulier ; les entreprises auront leur en-tête légal (nom, RCCM,
# IDNAT, NIF, siège, auteur) quand leurs comptes existeront.
INDIVIDUAL = "individual"


def _names(service: Service | None, key: str) -> dict[str, str]:
    if service is None:
        return {language: key for language in LANGUAGES}
    return {"fr": service.name_fr, "ln": service.name_ln, "en": service.name_en}


def frozen_facts(db: Session, mission: BotMission, provider_account_id: int, now: datetime) -> dict:
    """Ce qui entoure le devis au moment de son envoi et pourrait changer
    ensuite : qui l'émet, pour quel service et où, et les versions des
    conditions que le prestataire avait acceptées."""
    provider = profils.provider_profile(db, provider_account_id)
    specialty = db.get(Specialty, (mission.service, mission.specialty_code)) if mission.specialty_code else None
    return {
        "issuer": {"kind": INDIVIDUAL, "name": (provider.full_name if provider is not None else None) or ""},
        "service": _names(db.get(Service, mission.service), mission.service),
        "specialty": dict(specialty.names) if specialty is not None else None,
        # À distance, personne ne se déplace : la demande n'a pas de commune.
        "commune": mission.commune or None,
        # La date promise à l'envoi : une maintenance peut ensuite prolonger
        # `valid_until` (maintenance.extend_deadlines), jamais l'avancer.
        "valid_until": (now + devis.VALIDITY).isoformat(),
        "terms": conditions.accepted_versions(db, provider_account_id, conditions.PROVIDER, now),
    }


def _named(names: dict, lang: str) -> str:
    return names.get(lang) or names.get("fr") or ""


def _money(amount, currency: str) -> str:
    return " ".join(lignes_devis.amount_text(amount, currency))


def _paid_diagnostic(db: Session, quote: BotQuote) -> MissionDiagnostic | None:
    """Diagnostic payant de ce prestataire, fait avant l'envoi de ce devis :
    rappelé hors total, le client ne le paie pas deux fois. Un diagnostic fait
    garde son prix et son heure pour toujours."""
    row = db.get(MissionDiagnostic, quote.mission_id)
    if row is None or row.provider_account_id != quote.provider_account_id or row.fee <= 0:
        return None
    done_at = row.started_at or row.reported_at
    return row if done_at is not None and done_at <= quote.created_at else None


def document(db: Session, quote: BotQuote, lang: str) -> dict:
    """Tous les textes du PDF, dans la langue demandée, prêts à afficher."""
    facts = quote.document_facts
    lines = db.query(BotQuoteLine).filter(BotQuoteLine.quote_id == quote.id).order_by(BotQuoteLine.position).all()
    labels = {
        name: get_message(f"quote_pdf_{name}", lang)
        for name in (
            "title", "issuer", "mission", "service", "commune", "sent_at", "valid_until", "delay",
            "description", "quantity", "unit_price", "line_total", "total", "message", "note", "page",
        )
    }
    service = _named(facts["service"], lang)
    if facts["specialty"]:
        service = f"{service} – {_named(facts['specialty'], lang)}"
    diagnostic = _paid_diagnostic(db, quote)
    return {
        "lang": "fr" if lang == "ln" else lang,  # césures : pas de dictionnaire lingala
        "labels": labels,
        "reference": devis.reference(quote.mission_id, quote.quote_number),
        "version": get_message("quote_pdf_version", lang, version=quote.version),
        "issuer": facts["issuer"]["name"] or "—",
        "mission": f"NXH-{quote.mission_id:04d}",
        "service": service,
        "commune": facts["commune"],
        "sent_at": evenements.kinshasa_time(quote.created_at),
        "valid_until": evenements.kinshasa_time(datetime.fromisoformat(facts["valid_until"])),
        "delay": get_message("quote_pdf_delay_hours", lang, hours=quote.delay_hours),
        "lines": [
            {
                "description": line.description,
                "quantity": lignes_devis.quantity_text(line.quantity),
                "unit_price": _money(line.unit_price, quote.currency),
                "line_total": _money(line.line_total, quote.currency),
            }
            for line in lines
        ],
        "total": _money(quote.amount, quote.currency),
        "diagnostic": None
        if diagnostic is None
        else get_message("quote_pdf_diagnostic", lang, amount=_money(diagnostic.fee, diagnostic.currency)),
        "message": (quote.message or "").strip(),
    }


def render(content: dict, created_at: datetime) -> bytes:
    """Les octets du PDF. La date du fichier est celle de l'envoi du devis :
    deux lectures du même devis donnent le même fichier."""
    return typst.compile(
        str(TEMPLATE),
        root=str(TEMPLATE.parent),
        font_paths=[str(FONTS)],
        ignore_system_fonts=True,
        sys_inputs={"data": json.dumps(content, ensure_ascii=False)},
        timestamp=int(created_at.replace(tzinfo=timezone.utc).timestamp()),
        format="pdf",
    )


def quote_pdf(db: Session, quote: BotQuote, lang: str) -> bytes:
    return render(document(db, quote, lang if lang in LANGUAGES else "fr"), quote.created_at)


def file_name(quote: BotQuote) -> str:
    return f"{devis.reference(quote.mission_id, quote.quote_number)}-v{quote.version}.pdf"
