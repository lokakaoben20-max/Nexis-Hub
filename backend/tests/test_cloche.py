"""Textes de la cloche de l'app (backend/app/cloche.py).

Chaque notification d'une personne a un texte court dédié à l'app : un titre
et une phrase, en français, lingala et anglais, **sans montant ni numéro**
(seulement la référence de la mission et le nom d'un service du catalogue).
Les mêmes textes serviront au push.
"""

import json
import re
import string
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import cloche  # noqa: E402

LANGUAGES = ("fr", "ln", "en")
TRANSLATIONS = {lang: json.loads((ROOT / "translations" / f"{lang}.json").read_text(encoding="utf-8")) for lang in LANGUAGES}
TEXT_IDS = sorted({text_id for text_id in cloche.APP_TEXTS.values() if text_id is not None})


def _placeholders(template: str) -> set[str]:
    return {name for _literal, name, _spec, _conv in string.Formatter().parse(template) if name is not None}


@pytest.mark.parametrize("text_id", TEXT_IDS)
def test_every_bell_text_has_a_title_and_a_sentence_in_the_three_languages(text_id):
    title_key, body_key = cloche.text_keys(text_id)
    for lang in LANGUAGES:
        assert TRANSLATIONS[lang].get(title_key), f"{title_key} manque en {lang}"
        assert TRANSLATIONS[lang].get(body_key), f"{body_key} manque en {lang}"
    # Mêmes valeurs dans les trois langues.
    expected = _placeholders(TRANSLATIONS["fr"][body_key])
    for lang in LANGUAGES:
        assert _placeholders(TRANSLATIONS[lang][title_key]) == set(), title_key
        assert _placeholders(TRANSLATIONS[lang][body_key]) == expected, (body_key, lang)


@pytest.mark.parametrize("text_id", TEXT_IDS)
def test_no_bell_text_carries_an_amount_or_a_number(text_id):
    """Les textes ne citent que la mission (NXH-0042) et le nom d'un service :
    aucun chiffre écrit, aucune valeur d'argent, de code ou de téléphone."""
    for key in cloche.text_keys(text_id):
        for lang in LANGUAGES:
            template = TRANSLATIONS[lang][key]
            assert not re.search(r"\d", template), (key, lang, template)
            assert _placeholders(template) <= {"mission", "service"}, (key, lang)
            # Pas de HTML : l'app montre du texte brut.
            assert "<" not in template and ">" not in template, (key, lang)


def test_texts_of_the_bell_are_short():
    for text_id in TEXT_IDS:
        title_key, body_key = cloche.text_keys(text_id)
        for lang in LANGUAGES:
            assert len(TRANSLATIONS[lang][title_key]) <= 45, (title_key, lang)
            assert len(TRANSLATIONS[lang][body_key]) <= 160, (body_key, lang)


def test_every_listed_message_key_is_a_real_bot_text():
    for message_key in cloche.APP_TEXTS:
        assert message_key in TRANSLATIONS["fr"], message_key


def test_alerts_of_the_team_have_no_bell_text():
    assert not [key for key in cloche.APP_TEXTS if key.startswith("admin_")]


def _migration():
    import importlib.util

    path = ROOT / "backend" / "alembic" / "versions" / "c7d8e9f0a1b2_envois_des_notifications.py"
    spec = importlib.util.spec_from_file_location("migration_envois", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_team_alert_is_recognised_by_the_migration():
    """La migration marque `admin` les anciennes alertes à leur événement :
    chaque appel à `enqueue_admins` écrit un événement qu'elle reconnaît."""
    import ast

    prefixes = _migration().ADMIN_EVENT_PREFIXES
    found = []
    for path in sorted((ROOT / "backend" / "app").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            if name != "enqueue_admins":
                continue
            [event_key] = [keyword.value for keyword in node.keywords if keyword.arg == "event_key"]
            first = event_key.values[0] if isinstance(event_key, ast.JoinedStr) else event_key
            if isinstance(first, ast.FormattedValue) and getattr(first.value, "id", None) == "FAILURE_ALERT_PREFIX":
                from backend.app import notifications

                start = notifications.FAILURE_ALERT_PREFIX
            else:
                assert isinstance(first, ast.Constant), f"{path.name}:{node.lineno}"
                start = first.value
            found.append((f"{path.name}:{node.lineno}", start))
    assert len(found) > 15
    assert [where for where, start in found if not start.startswith(prefixes)] == []


def _literal_message_keys(path: Path) -> set[str]:
    """Clés de message écrites en clair dans un module qui crée des
    notifications pour des personnes (hors alertes de l'équipe)."""
    source = path.read_text(encoding="utf-8")
    keys = set(re.findall(r'message_key="([a-z0-9_]+)"', source))
    keys |= set(re.findall(r'"([a-z0-9_]+)" if ', source)) | set(re.findall(r' else "([a-z0-9_]+)"', source))
    return {key for key in keys if not key.startswith("admin_") and key in TRANSLATIONS["fr"]}


def test_every_text_the_events_send_to_a_person_has_its_bell_text():
    """Clés en clair (evenements.py, whatsapp_links.py) et clés composées
    (f-strings) : toutes ont leur entrée dans la cloche. `enqueue` refuse de
    toute façon une notification sans texte de cloche."""
    from backend.app import evenements, ledger

    written = _literal_message_keys(ROOT / "backend" / "app" / "evenements.py")
    written |= set(evenements.PROVIDER_DECISION_MESSAGES.values())
    written |= {"wa_link_telegram_code", "wa_link_telegram_confirmed", "wa_link_review_restored", "wa_link_review_suspended"}
    written |= {"new_mission_alert_specialty_remote"}
    written |= {f"mission_reminder_{tier}_provider{suffix}" for tier in ("10min", "20min") for suffix in ("", "_remote")}
    written |= {
        f"{key}{suffix}"
        for key in ("payment_wallet_confirmed_provider_notify", "payment_confirmed_provider_notify")
        for suffix in ("", "_remote")
    }
    written |= {f"dispute_decision_{role}" for role in ("client", "provider")}
    written |= {f"dispute_contested_notify_{role}" for role in ("client", "provider")}
    written |= {f"dispute_resolved_{decision}_{role}" for decision in ledger.DISPUTE_DECISIONS for role in ("client", "provider")}
    written |= {f"dispute_offer_received_{kind}" for kind in ledger.SETTLEMENT_OFFER_KINDS}
    written |= {f"dispute_offer_{event}_client" for event in ("declined", "expired")}
    written |= {"mission_photo_caption", "mission_voice_caption", "mission_video_note_caption"}
    assert len(written) > 60
    assert sorted(written - set(cloche.APP_TEXTS)) == []


def test_bot_only_messages_stay_out_of_the_bell():
    """Pièces jointes qui suivent une demande et code de liaison WhatsApp
    (fait pour Telegram seul) : pas dans la cloche."""
    for key in ("mission_photo_caption", "mission_voice_caption", "mission_video_note_caption", "wa_link_telegram_code"):
        assert cloche.APP_TEXTS[key] is None
        assert key not in cloche.SHOWN_MESSAGE_KEYS
