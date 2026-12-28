"""Phase 3, second flow : mission/devis extrait vers telegram_bot/mission.py.

Profils, missions et devis vivent dans le seul backend (fixture `live_backend`),
qui choisit les prestataires prévenus. Verrouille aussi le bug i18n
corrigé pendant l'extraction : l'alerte envoyée aux prestataires matchés était figée
en français (`get_message("new_mission_alert", "fr", ...)`), donc un prestataire
lingala ou anglophone la recevait dans la mauvaise langue.
"""

import asyncio
from decimal import Decimal
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("BOT_TOKEN", "123:ABC")

from messages import get_message
from telegram_bot import mission


class DummyResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class DummyAsyncClient:
    last_request = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json=None):
        DummyAsyncClient.last_request = {"url": url, "json": json}
        if url.endswith("/api/bot/quotes"):
            return DummyResponse({"status": "ok", "quote": {"id": 777}})
        return DummyResponse({"status": "ok"})

    async def patch(self, url, json=None):
        DummyAsyncClient.last_request = {"url": url, "json": json}
        return DummyResponse({"status": "ok"})

    async def get(self, url, params=None):
        return DummyResponse({"client": None, "provider": None})


class SentMessage:
    def __init__(self, chat_id, text, **kwargs):
        self.chat_id = chat_id
        self.text = text
        self.kwargs = kwargs


class DummyBot:
    """Capture les envois sortants — remplace l'instance aiogram réelle.

    Les handlers extraits utilisent `callback.bot` / `message.bot` plutôt qu'une
    variable globale `bot` : c'est ce qui rend ce mock possible sans monkeypatch
    d'un module tiers.
    """

    def __init__(self):
        self.messages = []
        self.photos = []
        self.voices = []
        self.video_notes = []

    async def send_message(self, chat_id, text, **kwargs):
        self.messages.append(SentMessage(chat_id, text, **kwargs))

    async def send_photo(self, chat_id, photo, caption=None, **kwargs):
        self.photos.append(SentMessage(chat_id, caption))

    async def send_voice(self, chat_id, voice, caption=None, **kwargs):
        self.voices.append(SentMessage(chat_id, caption))

    async def send_video_note(self, chat_id, video_note, **kwargs):
        self.video_notes.append(SentMessage(chat_id, video_note))
        return SentMessage(chat_id, video_note)


class DummyMessageObject:
    def __init__(self):
        self.edited_text = None
        self.texts = []
        self.markups = []

    async def edit_text(self, text, parse_mode=None, reply_markup=None):
        self.edited_text = text
        self.texts.append(text)
        self.markups.append(reply_markup)

    async def answer(self, text, parse_mode=None, reply_markup=None):
        self.edited_text = text
        self.texts.append(text)
        self.markups.append(reply_markup)

    async def edit_reply_markup(self, reply_markup=None):
        self.reply_markup = reply_markup


class DummyUser:
    def __init__(self, telegram_id, first_name="Test"):
        self.id = telegram_id
        self.first_name = first_name


class DummyCallback:
    def __init__(self, telegram_id, data="", bot=None):
        self.from_user = DummyUser(telegram_id)
        self.data = data
        self.message = DummyMessageObject()
        self.bot = bot or DummyBot()
        self.answered = None

    async def answer(self, text=None, show_alert=False):
        self.answered = text


class DummyMessage:
    def __init__(self, telegram_id, text="", bot=None):
        self.from_user = DummyUser(telegram_id)
        self.text = text
        self.voice = None
        self.photo = None
        self.video_note = None
        self.bot = bot or DummyBot()
        self.answers = []
        self.markups = []

    async def answer(self, text, parse_mode=None, reply_markup=None):
        self.answers.append(text)
        self.markups.append(reply_markup)


class DummyState:
    def __init__(self, data=None):
        self._data = data or {}
        self.cleared = False

    async def get_data(self):
        return self._data

    async def update_data(self, **kwargs):
        self._data.update(kwargs)

    async def set_state(self, state):
        self._data["_state"] = state

    async def clear(self):
        self.cleared = True
        self._data = {}


def _mission_request(**fields):
    return {
        "service": "service_plomberie",
        "commune": "Gombe",
        "currency": "USD",
        "description": "Fuite d'eau",
        "urgent": True,
        "language": "fr",
        "creation_key": "demande-test-1",
        "destination_latitude": -4.3076,
        "destination_longitude": 15.3125,
        "destination_landmark": "Portail bleu après la poste",
        **fields,
    }


def test_mission_alert_is_sent_in_each_provider_language(live_backend):
    """Régression : l'alerte était envoyée en français à tous les prestataires."""
    live_backend.client(900, first_name="Cliente")
    live_backend.provider(901, "Prestataire FR", language="fr")
    live_backend.provider(902, "Prestataire EN", language="en")
    live_backend.sent.clear()

    bot = DummyBot()
    callback = DummyCallback(telegram_id=900, data="mission_confirmer", bot=bot)
    asyncio.run(mission.mission_confirmer(callback, DummyState(data=_mission_request())))

    assert bot.messages == [], "le bot n'écrit qu'au client ; les alertes partent du backend"
    sent_by_provider = dict(live_backend.sent)
    assert set(sent_by_provider) == {901, 902}, "les deux prestataires matchés doivent être alertés"
    assert "Nouvelle demande" in sent_by_provider[901]
    assert "New request" in sent_by_provider[902], "le prestataire anglophone recevait l'alerte en français"


def test_confirming_twice_creates_one_mission_and_alerts_the_same_providers(live_backend):
    """Double clic ou réponse perdue : la même clé de création, une seule mission."""
    live_backend.client(900, first_name="Cliente")
    live_backend.provider(901)
    live_backend.sent.clear()

    first, second = DummyBot(), DummyBot()
    asyncio.run(mission.mission_confirmer(DummyCallback(900, data="mission_confirmer", bot=first), DummyState(data=_mission_request())))
    assert [chat_id for chat_id, _ in live_backend.sent] == [901]
    # Entre-temps un autre prestataire est devenu disponible : la liste
    # enregistrée avec la mission fait foi.
    live_backend.provider(903, "Nouveau")
    live_backend.sent.clear()
    asyncio.run(mission.mission_confirmer(DummyCallback(900, data="mission_confirmer", bot=second), DummyState(data=_mission_request())))

    from backend.app.models import BotMission

    with live_backend.database.SessionLocal() as session:
        assert session.query(BotMission).count() == 1
    # Le second essai rend la même mission : aucune nouvelle alerte.
    assert [chat_id for chat_id, _ in live_backend.sent] == []


def test_the_backend_alerts_the_best_available_providers_only(live_backend):
    """Le backend choisit : trois au plus, les mieux classés, jamais un
    prestataire passé indisponible (dans le bot ou la Mini App), en attente de
    vérification, ou le client lui-même."""
    live_backend.client(900, first_name="Cliente")
    live_backend.provider(900, "Le client aussi prestataire")
    live_backend.provider(941, "Débutant")
    live_backend.provider(942, "Bien noté", average_rating=4.5)
    live_backend.provider(943, "Partenaire", badge="partner")
    live_backend.provider(944, "Expert", badge="expert")
    live_backend.provider(945, "Indisponible", badge="partner", status="offline")
    live_backend.provider(946, "En attente", verified=False)
    live_backend.sent.clear()

    bot = DummyBot()
    asyncio.run(mission.mission_confirmer(DummyCallback(900, data="mission_confirmer", bot=bot), DummyState(data=_mission_request())))

    assert live_backend.alerted(1) == [942, 943, 944], "note 4.5 (45 points), puis partenaire (30), puis expert (20)"
    assert sorted(chat_id for chat_id, _ in live_backend.sent) == [942, 943, 944]


def test_mission_is_not_created_while_the_backend_is_down():
    bot = DummyBot()
    callback = DummyCallback(telegram_id=900, data="mission_confirmer", bot=bot)
    state = DummyState(data=_mission_request())
    asyncio.run(mission.mission_confirmer(callback, state))

    assert callback.answered == get_message("service_unavailable", "fr")
    assert bot.messages == [], "aucun prestataire prévenu d'une mission qui n'existe pas"
    assert state._data["creation_key"] == "demande-test-1", "la demande reste à l'écran pour un nouvel essai"


def _callback_data(markup) -> list[str]:
    return [button.callback_data for row in markup.inline_keyboard for button in row if button.callback_data]


def _quote_until_review(telegram_id, state, lines, currency="quote_currency_usd", delay="3", note="Disponible demain"):
    """Parcours du prestataire jusqu'à l'écran « Vérifiez votre devis » :
    devise, puis chaque ligne (description, prix), puis délai et message."""
    asyncio.run(mission.devis_devise_recue(DummyCallback(telegram_id, data=currency), state))
    for position, (description, price) in enumerate(lines):
        if position:
            asyncio.run(mission.devis_ajouter_ligne(DummyCallback(telegram_id, data="quote_line_add"), state))
        asyncio.run(mission.devis_ligne_description(DummyMessage(telegram_id, text=description), state))
        asyncio.run(mission.devis_ligne_prix(DummyMessage(telegram_id, text=price), state))
    asyncio.run(mission.devis_lignes_terminees(DummyCallback(telegram_id, data="quote_lines_done"), state))
    asyncio.run(mission.devis_delai_recu(DummyMessage(telegram_id, text=delay), state))
    review = DummyMessage(telegram_id, text=note)
    asyncio.run(mission.devis_message_recu(review, state))
    return review


def _start(live_backend, telegram_id, mission_id):
    state = DummyState()
    callback = DummyCallback(telegram_id, data=f"provider_accept_{mission_id}")
    asyncio.run(mission.accepter_mission_prestataire(callback, state))
    return state, callback


def test_a_detailed_quote_is_built_line_by_line_and_computed_by_the_server(live_backend):
    live_backend.client(910, first_name="Cliente")
    mission_id = live_backend.new_mission(910, alert=(911,), service="service_plomberie")
    live_backend.sent.clear()

    state, accepted = _start(live_backend, 911, mission_id)
    assert accepted.message.edited_text == get_message("quote_start_prompt", "fr", mission_id=mission_id)
    review = _quote_until_review(911, state, [("Main d'œuvre", "40"), ("Câble 2,5 mm", "3 x 5,50")])

    [text] = review.answers
    assert "• Main d&#x27;œuvre : <b>40.00 USD</b>" in text, "description échappée pour le HTML de Telegram"
    assert "• Câble 2,5 mm : 3 × 5.50 = <b>16.50 USD</b>" in text
    assert "Total payé par le client : <b>56.50 USD</b>" in text
    assert "Le matériel est à votre charge" in text, "le prestataire est prévenu avant l'envoi"
    assert "Vous recevrez : <b>" in text
    assert _callback_data(review.markups[0]) == ["quote_send", "quote_restart", "quote_cancel"]
    assert live_backend.sent == [], "rien n'est envoyé au client avant « Envoyer »"

    send = DummyCallback(911, data="quote_send")
    asyncio.run(mission.devis_envoyer(send, state))

    from backend.app.models import BotQuote, BotQuoteLine

    with live_backend.database.SessionLocal() as session:
        quote = session.query(BotQuote).one()
        lines = [(line.description, line.quantity, line.unit_price, line.line_total) for line in session.query(BotQuoteLine).order_by(BotQuoteLine.position)]
    assert (quote.mission_id, quote.provider_telegram_id, quote.amount, quote.status) == (mission_id, 911, Decimal("56.50"), "pending")
    assert lines == [
        ("Main d'œuvre", Decimal("1.00"), Decimal("40.00"), Decimal("40.00")),
        ("Câble 2,5 mm", Decimal("3.00"), Decimal("5.50"), Decimal("16.50")),
    ]
    assert state.cleared is True
    assert send.message.texts[-1] == get_message("quote_sent", "fr", reference=f"NXH-{mission_id:04d}-D1")
    assert _callback_data(send.message.markups[-1])[0] == f"quote_revise_{quote.id}"

    [(chat_id, sent)] = live_backend.sent
    assert chat_id == 910, "le client reçoit le devis, par le backend"
    assert "• Câble 2,5 mm : 3 × 5.50 = <b>16.50 USD</b>" in sent, "le client voit chaque ligne"
    assert "Total : <b>56.50 USD</b>" in sent
    buttons = [button["callback_data"] for row in live_backend.markups[0][1]["inline_keyboard"] for button in row]
    assert buttons == [f"quote_accept_{quote.id}", f"quote_reject_{quote.id}", f"quote_pdf_{quote.id}"]


def test_a_quote_in_francs_has_no_cents(live_backend):
    live_backend.client(910, first_name="Cliente")
    mission_id = live_backend.new_mission(910, alert=(911,))
    state, _ = _start(live_backend, 911, mission_id)
    asyncio.run(mission.devis_devise_recue(DummyCallback(911, data="quote_currency_cdf"), state))
    asyncio.run(mission.devis_ligne_description(DummyMessage(911, text="Travail complet"), state))

    refused = DummyMessage(911, text="2,5 x 1001")
    asyncio.run(mission.devis_ligne_prix(refused, state))
    assert refused.answers == [get_message("quote_line_price_invalid_cdf", "fr")]
    assert state._data["quote_lines"] == []

    accepted = DummyMessage(911, text="15 000")
    asyncio.run(mission.devis_ligne_prix(accepted, state))
    assert "Total provisoire : <b>15 000 FC</b>" in accepted.answers[0]


def test_line_price_is_never_rounded():
    assert mission.parse_line_price("35", "USD") == (None, Decimal("35"))
    assert mission.parse_line_price("3 x 12,50", "USD") == (Decimal("3"), Decimal("12.50"))
    assert mission.parse_line_price("2,5 × 4", "USD") == (Decimal("2.5"), Decimal("4"))
    for refused in ("35,555", "0", "-3", "abc", "3 x", "x 4", "1e3", "NaN"):
        assert mission.parse_line_price(refused, "USD") is None, refused
    assert mission.parse_line_price("12 500", "CDF") == (None, Decimal("12500"))
    assert mission.parse_line_price("12500,50", "CDF") is None


def test_removing_the_last_line_recomputes_the_quote(live_backend):
    live_backend.client(910, first_name="Cliente")
    mission_id = live_backend.new_mission(910, alert=(911,))
    state, _ = _start(live_backend, 911, mission_id)
    asyncio.run(mission.devis_devise_recue(DummyCallback(911, data="quote_currency_usd"), state))
    for position, (description, price) in enumerate([("Main d'œuvre", "40"), ("Déplacement", "5")]):
        if position:
            asyncio.run(mission.devis_ajouter_ligne(DummyCallback(911, data="quote_line_add"), state))
        asyncio.run(mission.devis_ligne_description(DummyMessage(911, text=description), state))
        asyncio.run(mission.devis_ligne_prix(DummyMessage(911, text=price), state))

    remove = DummyCallback(911, data="quote_line_remove")
    asyncio.run(mission.devis_retirer_ligne(remove, state))
    assert [line["description"] for line in state._data["quote_lines"]] == ["Main d'œuvre"]
    assert "Total provisoire : <b>40.00 USD</b>" in remove.message.edited_text
    assert "Déplacement" not in remove.message.edited_text


def test_a_line_is_not_kept_while_the_backend_is_down():
    state = DummyState(data={"quote_mission_id": 1, "quote_currency": "USD", "quote_lines": [], "quote_line_description": "Main d'œuvre"})
    message = DummyMessage(911, text="40")
    asyncio.run(mission.devis_ligne_prix(message, state))
    assert message.answers == [get_message("service_unavailable", "fr")]
    assert state._data["quote_lines"] == [], "la ligne attend un nouvel essai, rien n'est gardé sans le serveur"
    assert state.cleared is False


def test_a_provider_who_was_not_alerted_cannot_quote(live_backend):
    live_backend.provider(912, "Pas prévenu", communes=["Limete"])
    mission_id = live_backend.new_mission(910, alert=(911,))

    state = DummyState(data={"quote_mission_id": mission_id, "quote_currency": "USD", "quote_lines": [], "quote_line_description": "Main d'œuvre"})
    message = DummyMessage(912, text="50")
    asyncio.run(mission.devis_ligne_prix(message, state))

    assert message.answers == [get_message("money_error_provider_not_alerted", "fr")]
    assert state.cleared is True
    assert live_backend.mission(mission_id).status == "pending"


def test_the_quote_shows_the_provider_stats_held_by_the_backend(live_backend):
    live_backend.client(930, first_name="Cliente")
    live_backend.provider(931, "Nom Backend", average_rating=4.8, total_missions=12, success_rate=91, badge="partner")
    mission_id = live_backend.new_mission(930, alert=(931,))
    live_backend.sent.clear()

    state, _ = _start(live_backend, 931, mission_id)
    _quote_until_review(931, state, [("Travail complet", "50")])
    asyncio.run(mission.devis_envoyer(DummyCallback(931, data="quote_send"), state))

    [(_, sent)] = live_backend.sent
    assert "Nom Backend" in sent
    assert "4.8/5" in sent
    assert "12 missions" in sent
    assert "91% de réussite" in sent


def test_a_sent_quote_is_corrected_as_a_new_version(live_backend):
    live_backend.client(910, first_name="Cliente")
    mission_id = live_backend.new_mission(910, alert=(911,))
    state, _ = _start(live_backend, 911, mission_id)
    _quote_until_review(911, state, [("Travail complet", "50")])
    asyncio.run(mission.devis_envoyer(DummyCallback(911, data="quote_send"), state))

    from backend.app.models import BotQuote

    with live_backend.database.SessionLocal() as session:
        first_id = session.query(BotQuote).one().id
    live_backend.sent.clear()

    state = DummyState()
    revise = DummyCallback(911, data=f"quote_revise_{first_id}")
    asyncio.run(mission.corriger_devis(revise, state))
    assert revise.message.edited_text == get_message("quote_revise_prompt", "fr", reference=f"NXH-{mission_id:04d}-D1")
    _quote_until_review(911, state, [("Main d'œuvre", "40"), ("Pièce", "15")])
    send = DummyCallback(911, data="quote_send")
    asyncio.run(mission.devis_envoyer(send, state))

    with live_backend.database.SessionLocal() as session:
        quotes = {quote.version: (quote.status, quote.amount) for quote in session.query(BotQuote)}
    assert quotes == {1: ("replaced", Decimal("50.00")), 2: ("pending", Decimal("55.00"))}
    assert send.message.texts[-1] == get_message("quote_revised_sent", "fr", reference=f"NXH-{mission_id:04d}-D1", version=2)
    [(chat_id, sent)] = live_backend.sent
    assert chat_id == 910
    assert "Devis corrigé" in sent and "• Pièce : <b>15.00 USD</b>" in sent

    # Le bouton de la version remplacée ne corrige plus rien.
    stale = DummyCallback(911, data=f"quote_revise_{first_id}")
    asyncio.run(mission.corriger_devis(stale, DummyState()))
    assert stale.answered == get_message("money_error_quote_not_revisable", "fr")


def test_another_provider_cannot_correct_a_quote(live_backend):
    live_backend.client(910, first_name="Cliente")
    live_backend.provider(912, "Autre")
    mission_id = live_backend.new_mission(910, alert=(911, 912))
    state, _ = _start(live_backend, 911, mission_id)
    _quote_until_review(911, state, [("Travail complet", "50")])
    asyncio.run(mission.devis_envoyer(DummyCallback(911, data="quote_send"), state))

    from backend.app.models import BotQuote

    with live_backend.database.SessionLocal() as session:
        quote_id = session.query(BotQuote).one().id
    other = DummyCallback(912, data=f"quote_revise_{quote_id}")
    other_state = DummyState()
    asyncio.run(mission.corriger_devis(other, other_state))
    assert other_state._data == {}, "aucun parcours ouvert sur le devis d'un autre"


def test_cancelling_sends_nothing(live_backend):
    live_backend.client(910, first_name="Cliente")
    mission_id = live_backend.new_mission(910, alert=(911,))
    live_backend.sent.clear()
    state, _ = _start(live_backend, 911, mission_id)
    _quote_until_review(911, state, [("Travail complet", "50")])

    cancel = DummyCallback(911, data="quote_cancel")
    asyncio.run(mission.devis_annuler(cancel, state))
    assert cancel.message.texts[-1] == get_message("quote_cancelled", "fr")
    assert live_backend.sent == []
    assert live_backend.mission(mission_id).status == "pending"

    stale = DummyCallback(911, data="quote_send")
    asyncio.run(mission.devis_bouton_perime(stale))
    assert stale.answered == get_message("quote_session_lost", "fr")


def test_provider_skip_is_counted_by_the_backend_once(live_backend):
    mission_id = live_backend.new_mission(42, alert=(920,))

    for _ in range(2):
        callback = DummyCallback(telegram_id=920, data=f"provider_skip_{mission_id}", bot=DummyBot())
        asyncio.run(mission.passer_mission_prestataire(callback))

    assert live_backend.profile(920)["provider"]["consecutive_ignored"] == 1


def test_provider_skip_says_so_when_the_backend_is_down():
    callback = DummyCallback(telegram_id=920, data="provider_skip_1", bot=DummyBot())
    asyncio.run(mission.passer_mission_prestataire(callback))

    assert callback.answered is not None
    assert callback.message.edited_text is None


class _VideoNote:
    def __init__(self, file_id):
        self.file_id = file_id


def test_a_video_note_is_kept_with_the_mission_and_sent_to_the_providers(live_backend):
    """Note vidéo ronde de Telegram : acceptée comme la note vocale, rangée
    dans le backend avec la mission, et transmise aux prestataires prévenus."""
    live_backend.client(900, first_name="Cliente")
    live_backend.provider(901)
    live_backend.sent.clear()

    state = DummyState(data={**_mission_request(), "description_parts": [], "photo_file_ids": [], "voice_file_ids": []})
    message = DummyMessage(telegram_id=900)
    message.video_note = _VideoNote("video-note-1")
    asyncio.run(mission.description_recue(message, state))
    assert message.answers[0].startswith(get_message("media_video_note_added", "fr", count=1))

    bot = DummyBot()
    asyncio.run(mission.mission_confirmer(DummyCallback(900, data="mission_confirmer", bot=bot), state))

    from backend.app.models import MissionMedia

    with live_backend.database.SessionLocal() as session:
        stored = [(media.kind, media.external_id) for media in session.query(MissionMedia).all()]
    assert stored == [("video_note", "video-note-1")]
    to_provider = [text for chat_id, text in live_backend.sent if chat_id == 901]
    # Alerte, note vidéo (sans texte), puis le numéro de mission.
    assert to_provider[1:] == ["[video_note video-note-1]", get_message("mission_video_note_caption", "fr", mission_id=1)]


def test_an_unsupported_message_is_still_refused():
    state = DummyState(data={**_mission_request(), "description_parts": [], "photo_file_ids": [], "voice_file_ids": []})
    message = DummyMessage(telegram_id=900)  # ni texte, ni photo, ni note vocale ou vidéo (un autocollant, par exemple)

    asyncio.run(mission.description_recue(message, state))

    assert message.answers == [get_message("media_invalid", "fr")]
