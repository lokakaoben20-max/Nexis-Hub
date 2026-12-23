"""Mode maintenance dans le service WhatsApp (backend/app/maintenance.py) :
NexisHub en maintenance, la personne lit « NexisHub est en maintenance »
dans sa langue, rien ne commence et son étape ne bouge pas ; à la
réouverture, elle reprend là où elle en était.

Banc d'essai : whatsapp_bot/tests/conftest.py (vrai backend, faux Meta, vrai
Redis)."""

from __future__ import annotations

import pytest

from backend.app import interrupteurs
from messages import get_message
from whatsapp_bot.tests.conftest import run

pytestmark = pytest.mark.conditions_reelles


def switch(bench, open_):
    with bench.main.database.SessionLocal() as db:
        interrupteurs.switch(db, interrupteurs.SERVICE, open=open_, reason="test", source="cli")
    # L'état du service est gardé quelques secondes : le test ne les attend pas.
    bench.service.conversation.backend._status_at = None


def test_a_person_is_told_in_their_language_and_resumes_after_maintenance(bench):
    async def scenario():
        async with bench:
            await bench.register("Mado", language="ln")
            switch(bench, False)
            (said,) = await bench.say("menu")
            assert said.text == get_message("maintenance_message", "ln")

            switch(bench, True)
            reply = await bench.say("menu")
            assert reply and reply[0].text != get_message("maintenance_message", "ln")

    run(scenario)


def test_a_new_person_is_told_in_french_and_nothing_is_created(bench):
    async def scenario():
        async with bench:
            switch(bench, False)
            (said,) = await bench.say("Bonjour")
            assert said.text == get_message("maintenance_message", "fr")

    run(scenario)
    from backend.app.models import ChannelIdentity

    with bench.main.database.SessionLocal() as db:
        assert db.query(ChannelIdentity).filter_by(channel="whatsapp").count() == 0


def test_maintenance_starting_during_a_message_reads_as_maintenance(bench):
    """Coupé entre la lecture de l'état et l'action : le refus `maintenance`
    du backend est dit comme tel, pas comme une erreur."""

    async def scenario():
        async with bench:
            await bench.register("Mado")
            await bench.service.conversation.backend.under_maintenance()  # lu ouvert, gardé 10 s
            with bench.main.database.SessionLocal() as db:
                interrupteurs.switch(db, interrupteurs.SERVICE, open=False, reason="test", source="cli")
            (said,) = await bench.say("menu")
            assert said.text == get_message("maintenance_message", "fr")

    run(scenario)
