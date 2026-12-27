"""Vérification obligatoire des prestataires (V5_MIGRATION_PLAN.md).

Un prestataire ne doit pas être matchable tant que son identité (pièce + vidéo,
dans l'app seulement) n'est pas acceptée et qu'un admin ne l'a pas activé. Les décisions de l'admin passent par le backend, qui désigne le prestataire par
son compte Nexis (`admin_<action>_provider_acc_<compte>`).
"""

import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("BOT_TOKEN", "123:ABC")

from messages import get_message  # noqa: E402
from telegram_bot import admin, registration  # noqa: E402


class DummyBot:
    def __init__(self):
        self.messages = []
        self.photos = []

    async def send_message(self, chat_id, text, **kwargs):
        self.messages.append((chat_id, text))

    async def send_photo(self, chat_id, photo, caption=None, **kwargs):
        self.photos.append((chat_id, caption))


class DummyMessageObject:
    async def edit_text(self, text, parse_mode=None, reply_markup=None):
        pass

    async def answer(self, text, parse_mode=None, reply_markup=None):
        pass


class DummyUser:
    def __init__(self, telegram_id):
        self.id = telegram_id
        self.first_name = "Test"


class DummyCallback:
    def __init__(self, telegram_id, data="", bot=None):
        self.from_user = DummyUser(telegram_id)
        self.data = data
        self.message = DummyMessageObject()
        self.bot = bot or DummyBot()

    async def answer(self, text=None, show_alert=False):
        pass


class DummyMessage:
    def __init__(self, telegram_id, photo=True):
        self.from_user = DummyUser(telegram_id)
        self.photo = [type("P", (), {"file_id": f"file_{telegram_id}"})] if photo else None
        self.text = None
        self.voice = None

    async def answer(self, text, parse_mode=None, reply_markup=None):
        pass


class DummyState:
    def __init__(self, data=None):
        self._data = data or {}

    async def get_data(self):
        return self._data

    async def update_data(self, **kwargs):
        self._data.update(kwargs)

    async def set_state(self, state):
        pass

    async def clear(self):
        self._data = {}


ADMIN = 999


def test_pending_verification_provider_is_never_alerted(live_backend):
    live_backend.provider(1001, verified=False, services=["service_plomberie"], communes=["Gombe"])

    mission_id = live_backend.new_mission(42, service="service_plomberie", commune="Gombe")

    assert live_backend.alerted(mission_id) == [], "pending_verification reste invisible du matching"


class RecordingCallback(DummyCallback):
    """Garde les réponses (toasts, alertes) et les messages envoyés."""

    def __init__(self, telegram_id, data="", bot=None):
        super().__init__(telegram_id, data, bot)
        self.answers = []
        self.sent = []
        recorder = self

        class Message(DummyMessageObject):
            async def answer(self, text, parse_mode=None, reply_markup=None):
                recorder.sent.append(text)

        self.message = Message()

    async def answer(self, text=None, show_alert=False):
        self.answers.append((text, show_alert))


def test_registration_asks_no_id_photo_and_sends_the_person_to_the_app(live_backend):
    """Le bot ne prend plus ni pièce ni selfie (décision de Ben du
    25/12/2026) : après les communes viennent les réalisations, et à la fin
    la personne apprend que son identité se vérifie dans l'app."""
    telegram_id = 1010
    state = DummyState(data={
        "provider_phone": "+243800001010",
        "provider_full_name": "Nouveau Prestataire",
        "provider_services": ["service_plomberie"],
        "provider_communes": ["Gombe"],
        "language": "fr",
    })

    asyncio.run(registration.terminer_inscription_prestataire(DummyCallback(telegram_id, "provider_communes_done"), state))
    assert state._data["provider_portfolio_file_ids"] == []
    assert not hasattr(registration, "recevoir_selfie") and not hasattr(registration, "recevoir_document_identite")

    callback = RecordingCallback(telegram_id, "provider_portfolio_done")
    asyncio.run(registration.finaliser_inscription_prestataire(callback, state))

    provider = live_backend.profile(telegram_id)["provider"]
    assert provider["status"] == "pending_verification", "ne doit jamais devenir 'available' directement à l'inscription"
    assert provider["is_verified"] is False and provider["identity_verified"] is False
    assert provider["id_document_file_id"] is None and provider["selfie_file_id"] is None
    assert get_message("provider_identity_in_app", "fr") in callback.sent

    mission_id = live_backend.new_mission(42, service="service_plomberie", commune="Gombe")
    assert live_backend.alerted(mission_id) == []


def test_admin_cannot_activate_a_provider_before_his_identity_is_accepted(live_backend):
    live_backend.grant_admin(ADMIN)
    account_id = live_backend.provider(1020, "A Verifier", verified=False, services=["service_plomberie"], communes=["Gombe"])
    live_backend.sent.clear()

    refused = RecordingCallback(ADMIN, data=f"admin_verify_provider_acc_{account_id}")
    asyncio.run(admin.admin_verify_provider(refused))

    assert refused.answers == [(admin.PROVIDER_REFUSALS["identity_not_verified"], True)]
    assert live_backend.profile(1020)["provider"]["status"] == "pending_verification"
    assert live_backend.sent == [], "personne n'est prévenu d'une activation qui n'a pas eu lieu"


def test_admin_verify_provider_makes_him_matchable(live_backend):
    live_backend.grant_admin(ADMIN)
    account_id = live_backend.provider(1020, "A Verifier", verified=False, services=["service_plomberie"], communes=["Gombe"])
    live_backend.identity_accepted(1020)
    live_backend.sent.clear()
    dummy_bot = DummyBot()

    asyncio.run(admin.admin_verify_provider(DummyCallback(ADMIN, data=f"admin_verify_provider_acc_{account_id}", bot=dummy_bot)))

    assert live_backend.profile(1020)["provider"]["status"] == "available"
    assert [chat_id for chat_id, _ in live_backend.sent] == [1020], "le prestataire est notifié par le backend"
    mission_id = live_backend.new_mission(42, service="service_plomberie", commune="Gombe")
    assert live_backend.alerted(mission_id) == [1020], "matchable après approbation"


def test_admin_reject_provider_keeps_provider_excluded(live_backend):
    live_backend.grant_admin(ADMIN)
    account_id = live_backend.provider(1030, "A Refuser", verified=False, services=["service_plomberie"], communes=["Gombe"])
    live_backend.sent.clear()
    dummy_bot = DummyBot()

    asyncio.run(admin.admin_reject_provider(DummyCallback(ADMIN, data=f"admin_reject_provider_acc_{account_id}", bot=dummy_bot)))

    assert live_backend.profile(1030)["provider"]["status"] == "rejected"
    assert [chat_id for chat_id, _ in live_backend.sent] == [1030], "le prestataire est prévenu du refus"
    mission_id = live_backend.new_mission(42, service="service_plomberie", commune="Gombe")
    assert live_backend.alerted(mission_id) == []


def test_an_old_button_with_a_telegram_id_decides_nothing(live_backend):
    """Les anciens boutons (id Telegram ou numéro SQLite) ne désignent
    personne de façon sûre : refusés, rien ne change."""
    live_backend.grant_admin(ADMIN)
    live_backend.provider(1040, verified=False)
    dummy_bot = DummyBot()

    asyncio.run(admin.admin_verify_provider(DummyCallback(ADMIN, data="admin_verify_provider_1040", bot=dummy_bot)))

    assert live_backend.profile(1040)["provider"]["status"] == "pending_verification"
    assert dummy_bot.messages == []


def test_a_registration_left_at_the_old_id_photo_step_continues_with_the_portfolio(live_backend):
    """Inscription commencée avant le changement (état gardé dans Redis) : la
    photo envoyée n'est pas prise comme pièce, la personne repart à l'étape
    des réalisations, sans perdre ce qu'elle avait déjà rempli."""
    sent = []

    class Message(DummyMessage):
        async def answer(self, text, parse_mode=None, reply_markup=None):
            sent.append(text)

    state = DummyState(data={"provider_full_name": "Ancienne Étape", "language": "fr"})

    asyncio.run(registration.ancienne_etape_identite(Message(1050), state))

    assert state._data == {"provider_full_name": "Ancienne Étape", "language": "fr", "provider_portfolio_file_ids": []}
    assert sent == [get_message("provider_identity_moved_to_app", "fr"), get_message("provider_portfolio_prompt", "fr")]
    assert registration.ANCIENNES_ETAPES_IDENTITE == ("ProviderRegistration:id_document", "ProviderRegistration:selfie")
