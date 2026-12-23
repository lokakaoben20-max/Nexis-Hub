"""Mode maintenance dans le bot Telegram (telegram_bot/maintenance.py), contre
le vrai backend : NexisHub en maintenance, la personne lit « NexisHub est en
maintenance » dans sa langue et rien ne commence ; les admins passent."""

import asyncio
import os

import pytest

os.environ.setdefault("BOT_TOKEN", "123:ABC")

from aiogram.types import CallbackQuery, Chat, Message, User  # noqa: E402

from backend.app import interrupteurs  # noqa: E402
from backend.tests import profils_de_test  # noqa: E402
from messages import get_message  # noqa: E402
from telegram_bot import backend_client  # noqa: E402
from telegram_bot.maintenance import MaintenanceGate  # noqa: E402

ADMIN_ID = 900


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def backend(live_backend, monkeypatch):
    # L'état du service est gardé quelques secondes : jamais d'un test à l'autre.
    monkeypatch.setattr(backend_client, "_service_status", {"at": None, "maintenance": False})
    with live_backend.database.SessionLocal() as db:
        profils_de_test.client(db, 42, language="ln")
        profils_de_test.admin(db, ADMIN_ID)
        db.commit()
    return live_backend


def switch(backend, open_):
    with backend.database.SessionLocal() as db:
        interrupteurs.switch(db, interrupteurs.SERVICE, open=open_, reason="test", source="cli")
    backend_client._service_status.update(at=None)


@pytest.fixture
def said(monkeypatch):
    said = []

    async def callback_answer(self, text=None, show_alert=False, **kwargs):
        said.append((text, show_alert))

    async def message_answer(self, text, **kwargs):
        said.append((text, None))

    monkeypatch.setattr(CallbackQuery, "answer", callback_answer)
    monkeypatch.setattr(Message, "answer", message_answer)
    return said


def message_event(telegram_id, text="bonjour"):
    user = User(id=telegram_id, is_bot=False, first_name="Marie", language_code="fr")
    chat = Chat(id=telegram_id, type="private")
    return Message.model_construct(message_id=1, date=0, chat=chat, from_user=user, text=text), user


def callback_event(telegram_id, data="client_demande"):
    user = User(id=telegram_id, is_bot=False, first_name="Marie", language_code="fr")
    return CallbackQuery.model_construct(id="1", from_user=user, chat_instance="c", data=data, message=None), user


def through_gate(event, user):
    ran = []

    async def handler(event, data):
        ran.append(event)

    run(MaintenanceGate()(handler, event, {"event_from_user": user}))
    return bool(ran)


def test_everything_goes_through_while_nexishub_runs(backend, said):
    assert through_gate(*message_event(42)) is True
    assert said == []


def test_a_person_is_told_in_their_language_and_nothing_starts(backend, said):
    switch(backend, False)

    assert through_gate(*message_event(42)) is False
    assert through_gate(*callback_event(42)) is False
    expected = get_message("maintenance_message", "ln")
    assert said == [(expected, None), (expected, True)]

    # Une personne inconnue du backend : la langue de son Telegram.
    assert through_gate(*message_event(43)) is False
    assert said[-1] == (get_message("maintenance_message", "fr"), None)


def test_admins_keep_every_tool_during_maintenance(backend, said):
    switch(backend, False)
    assert through_gate(*message_event(ADMIN_ID, "/rouvrir service fini")) is True
    assert said == []


def test_the_bot_lets_people_back_in_once_reopened(backend, said):
    switch(backend, False)
    assert through_gate(*message_event(42)) is False
    switch(backend, True)
    assert through_gate(*message_event(42)) is True


def test_the_status_is_read_once_for_a_burst_of_messages(backend, monkeypatch):
    calls = []
    real = backend_client.httpx.AsyncClient.get

    async def counting_get(self, url, *args, **kwargs):
        if url.endswith("/api/service-status"):
            calls.append(url)
        return await real(self, url, *args, **kwargs)

    monkeypatch.setattr(backend_client.httpx.AsyncClient, "get", counting_get)
    for second in (0.0, 3.0, 9.0):
        assert run(backend_client.under_maintenance(now=1000.0 + second)) is False
    assert len(calls) == 1
    assert run(backend_client.under_maintenance(now=1011.0)) is False
    assert len(calls) == 2


def test_a_backend_refusal_during_a_flow_reads_as_maintenance():
    """Coupé entre le filtre et l'action : le refus `maintenance` du backend
    est traduit comme les autres refus d'argent."""
    for lang in ("fr", "ln", "en"):
        assert get_message("money_error_maintenance", lang) == get_message("maintenance_message", lang)
        assert "maintenance" in get_message("maintenance_message", lang).lower() or lang == "ln"
