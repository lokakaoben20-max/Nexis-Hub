"""Demande WhatsApp avec spécialité, façon d'intervenir et type de lieu (Ben,
04/12) : mêmes choix que sur Telegram, pour la même mission en base.
À distance, aucun lieu n'est demandé ; une spécialité absente de la liste
part à l'équipe, sans mission ni prestataire prévenu ni paiement.

Banc d'essai : whatsapp_bot/tests/conftest.py (vrai backend, faux Meta, vrai
Redis).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from messages import get_message
from whatsapp_bot import demande
from whatsapp_bot.fake_meta import DEFAULT_BSUID
from whatsapp_bot.tests.conftest import TELEGRAM_KEY, run, verified_provider

pytestmark = pytest.mark.conditions_reelles

GOMBE = (-4.3076, 15.3125)
LANDMARK = "Portail bleu après la poste"
DESCRIPTION = "La fuite revient sous l'évier depuis hier."
ADMIN = 900


def _choices(sent) -> list[str]:
    return [choice_id for message in sent for choice_id, _title in message.choices]


def _publish(main, code, modes, *, active=True, names=None):
    from backend.app import ledger, specialties
    from backend.tests import profils_de_test

    with main.database.SessionLocal() as db:
        if ledger.account_id_for(db, ledger.TELEGRAM, ADMIN) is None:
            profils_de_test.admin(db, ADMIN)
        specialties.publish(
            db, admin_account_id=ledger.account_id_for(db, ledger.TELEGRAM, ADMIN), service_key="service_plomberie",
            code=code, names=names or {"fr": code.capitalize(), "ln": code, "en": code}, position=1, is_active=active,
            modes=modes, diagnostic="requis",
        )
        db.commit()


@pytest.fixture
def plumbing(bench):
    _publish(bench.main, "fuites", ["sur_place", "a_distance"], names={"fr": "Fuites d'eau", "ln": "Mai", "en": "Leaks"})
    _publish(bench.main, "debouchage", ["sur_place"])
    return bench


def _specialist(main, telegram_id, choices, commune="Gombe") -> int:
    """Plombier vérifié avec ces spécialités (code, modes, lieux)."""
    from fastapi.testclient import TestClient

    account_id = verified_provider(main, telegram_id, service="service_plomberie", commune=commune)
    headers = {"X-API-Key": TELEGRAM_KEY, "X-Actor-Channel": "telegram", "X-Actor-Id": str(telegram_id)}
    body = {"specialties": [
        {"service_key": "service_plomberie", "specialty_code": code, "modes": modes, "place_types": places}
        for code, modes, places in choices
    ]}
    with TestClient(main.app) as api:
        response = api.put("/api/me/provider-profile/specialties", json=body, headers=headers)
        assert response.status_code == 200, response.json()
    return account_id


def _missions(main):
    from backend.app.models import BotMission

    with main.database.SessionLocal() as db:
        return db.execute(select(BotMission).order_by(BotMission.mission_id)).scalars().all()


def _alerted(main):
    from backend.app.models import Notification

    with main.database.SessionLocal() as db:
        rows = db.execute(select(Notification).where(Notification.message_key.in_(("new_mission_alert_specialty", "new_mission_alert_specialty_remote")))).scalars()
        return sorted(row.recipient_account_id for row in rows)


def test_a_remote_request_never_asks_for_the_place(plumbing):
    remote = _specialist(plumbing.main, 7, [("fuites", ["a_distance"], [])], commune="Limete")
    _specialist(plumbing.main, 8, [("fuites", ["sur_place"], ["house"])])

    async def scenario():
        async with plumbing:
            await plumbing.register()
            await plumbing.tap("menu:new_request")
            specialties = await plumbing.tap("svc:service_plomberie")
            assert _choices(specialties) == ["spc:debouchage", "spc:fuites", demande.MISSING_ROW, demande.BACK]
            modes = await plumbing.tap("spc:fuites")
            assert _choices(modes) == ["m:mode:sur_place", "m:mode:a_distance", demande.BACK]
            urgent = await plumbing.tap("m:mode:a_distance")
            assert "Plomberie" in urgent[-1].text
            # « Retour » depuis l'urgence revient au choix du mode.
            assert _choices(await plumbing.tap(demande.BACK)) == _choices(modes)
            await plumbing.tap("m:mode:a_distance")
            currency = await plumbing.tap(demande.URGENT_NO)
            assert _choices(currency) == ["m:cur:USD", "m:cur:CDF", demande.BACK], "ni commune ni position"
            assert _choices(await plumbing.tap(demande.BACK)) == [demande.URGENT_YES, demande.URGENT_NO, demande.BACK]
            await plumbing.tap(demande.URGENT_NO)
            await plumbing.tap("m:cur:USD")
            recap = (await plumbing.say(DESCRIPTION))[-1]
            assert "Spécialité : *Fuites d'eau*" in recap.text and "Intervention : *À distance*" in recap.text
            assert "Repère" not in recap.text and "Commune" not in recap.text
            saved = await plumbing.tap(demande.CONFIRM)
            assert "NXH-0001" in saved[0].text

    run(scenario)
    (mission,) = _missions(plumbing.main)
    assert (mission.specialty_code, mission.mode, mission.place_type, mission.destination_landmark) == ("fuites", "a_distance", None, None)
    assert mission.commune is None
    assert _alerted(plumbing.main) == [remote]
    from backend.app.models import Notification
    from backend.app import evenements

    with plumbing.main.database.SessionLocal() as db:
        evenements.mission_reminder(db, mission, [remote], "10min")
        notifications = db.scalars(select(Notification).where(Notification.recipient_account_id == remote))
        remote_notices = [n for n in notifications if n.message_key.endswith("_remote")]
        assert {n.message_key for n in remote_notices} == {
            "new_mission_alert_specialty_remote", "mission_reminder_10min_provider_remote",
        }
        assert all("commune" not in n.params for n in remote_notices)


def test_an_on_site_request_asks_for_the_place_type_then_the_place(plumbing):
    matching = _specialist(plumbing.main, 7, [("debouchage", ["sur_place"], ["apartment"])])
    _specialist(plumbing.main, 8, [("debouchage", ["sur_place"], ["office"])])

    async def scenario():
        async with plumbing:
            await plumbing.register()
            await plumbing.tap("menu:new_request")
            await plumbing.tap("svc:service_plomberie")
            places = await plumbing.tap("spc:debouchage")
            assert _choices(places) == [
                "plc:house", "plc:apartment", "plc:office", "plc:shop", "plc:industrial_site", demande.BACK, demande.CANCEL,
            ], "tous les bâtiments, site industriel compris"
            await plumbing.tap("plc:apartment")
            assert _choices(await plumbing.tap(demande.BACK)) == _choices(places), "« Retour » : le type de lieu"
            await plumbing.tap("plc:apartment")
            communes = await plumbing.tap(demande.URGENT_YES)
            assert "com:Gombe" in _choices(communes)
            await plumbing.tap("com:Gombe")
            await plumbing.locate(*GOMBE)
            await plumbing.say(LANDMARK)
            await plumbing.tap("m:cur:CDF")
            recap = (await plumbing.say(DESCRIPTION))[-1]
            assert "Intervention : *Sur place · appartement*" in recap.text and LANDMARK in recap.text
            await plumbing.tap(demande.CONFIRM)

    run(scenario)
    (mission,) = _missions(plumbing.main)
    assert (mission.specialty_code, mission.mode, mission.place_type) == ("debouchage", "sur_place", "apartment")
    assert mission.destination_landmark == LANDMARK
    assert mission.commune == "Gombe"
    assert _alerted(plumbing.main) == [matching]


def test_a_missing_specialty_goes_to_the_team_and_nowhere_else(plumbing):
    from backend.app.models import BotMission, ClientServiceRequest

    _specialist(plumbing.main, 7, [("fuites", ["sur_place"], ["house"])])

    async def scenario():
        async with plumbing:
            await plumbing.register()
            await plumbing.tap("menu:new_request")
            await plumbing.tap("svc:service_plomberie")
            asked = await plumbing.tap(demande.MISSING_ROW)
            assert asked[-1].text == get_message("wa_missing_specialty_name", "fr")
            assert (await plumbing.say("x"))[-1].text == get_message("missing_specialty_name_invalid", "fr")
            await plumbing.say("Chauffe-eau solaire")
            sent = await plumbing.say("Poser un chauffe-eau solaire sur le toit, à Gombe")
            assert sent[0].text.startswith("✅ *Envoyé à l'équipe NexisHub.*")

    run(scenario)
    with plumbing.main.database.SessionLocal() as db:
        requests = db.execute(select(ClientServiceRequest)).scalars().all()
        assert [(r.service_key, r.requested_specialty) for r in requests] == [("service_plomberie", "Chauffe-eau solaire")]
        assert db.query(BotMission).count() == 0
        from backend.app.models import Notification

        assert db.execute(select(Notification).where(Notification.message_key.like("new_mission_alert%"))).first() is None


def test_a_specialty_withdrawn_before_confirming_is_chosen_again_without_losing_the_request(plumbing):
    _specialist(plumbing.main, 7, [("fuites", ["sur_place"], ["house"])])

    async def scenario():
        async with plumbing:
            await plumbing.register()
            await plumbing.tap("menu:new_request")
            await plumbing.tap("svc:service_plomberie")
            await plumbing.tap("spc:debouchage")
            await plumbing.tap("plc:house")
            await plumbing.tap(demande.URGENT_YES)
            await plumbing.tap("com:Gombe")
            await plumbing.locate(*GOMBE)
            await plumbing.say(LANDMARK)
            await plumbing.tap("m:cur:USD")
            await plumbing.say(DESCRIPTION)
            # L'équipe retire « débouchage » pendant que le client relit.
            _publish(plumbing.main, "debouchage", ["sur_place"], active=False)
            changed = await plumbing.tap(demande.CONFIRM)
            assert changed[0].text == get_message("wa_specialty_changed", "fr")
            assert _choices(changed[1:]) == ["spc:fuites", demande.MISSING_ROW, demande.BACK]
            await plumbing.tap("spc:fuites")
            await plumbing.tap("m:mode:sur_place")
            recap = (await plumbing.tap("plc:house"))[-1]
            assert _choices([recap]) == [demande.CONFIRM, demande.EDIT, demande.CANCEL], "retour direct au récapitulatif"
            assert LANDMARK in recap.text and "Fuites" in recap.text
            await plumbing.tap(demande.CONFIRM)

    run(scenario)
    (mission,) = _missions(plumbing.main)
    assert (mission.specialty_code, mission.place_type, mission.destination_landmark) == ("fuites", "house", LANDMARK)


def test_the_client_reads_a_sheet_chooses_it_and_the_request_keeps_its_copy(plumbing):
    from backend.app import specialty_sheets

    sheet = {"fr": {"description": "Trouver la fuite et la réparer.", "included": ["Recherche"], "excluded": ["Carrelage"]}}
    with plumbing.main.database.SessionLocal() as db:
        specialty_sheets.publish(db, "service_plomberie", "fuites", "v1", sheet)
        db.commit()
    _specialist(plumbing.main, 7, [("fuites", ["a_distance"], [])])

    async def scenario():
        async with plumbing:
            await plumbing.register()
            await plumbing.tap("menu:new_request")
            specialties = await plumbing.tap("svc:service_plomberie")
            assert _choices(specialties) == [
                "spc:debouchage", "spc:fuites", demande.SHEETS_ROW, demande.MISSING_ROW, demande.BACK,
            ]
            sheets = await plumbing.tap(demande.SHEETS_ROW)
            assert _choices(sheets) == ["inf:fuites", demande.BACK], "seulement les spécialités qui ont une fiche"
            shown = await plumbing.tap("inf:fuites")
            assert "Trouver la fuite et la réparer." in shown[0].text and "Carrelage" in shown[0].text
            assert _choices(shown) == ["spc:fuites", demande.BACK]
            assert _choices(await plumbing.tap(demande.BACK)) == _choices(sheets)
            await plumbing.tap("inf:fuites")
            await plumbing.tap("spc:fuites")
            await plumbing.tap("m:mode:a_distance")
            await plumbing.tap(demande.URGENT_NO)
            await plumbing.tap("m:cur:USD")
            recap = (await plumbing.say(DESCRIPTION))[-1]
            assert "Aucun paiement maintenant" in recap.text
            await plumbing.tap(demande.CONFIRM)

    run(scenario)
    (mission,) = _missions(plumbing.main)
    assert mission.specialty_sheet == {"version": "v1", "content": sheet}


def test_resume_a_remote_whatsapp_draft_waiting_for_commune(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            await plumbing.tap("menu:new_request")
            await plumbing.tap("svc:service_plomberie")
            await plumbing.tap("spc:fuites")
            await plumbing.tap("m:mode:a_distance")
            await plumbing.store.save_conversation(DEFAULT_BSUID, {
                "step": demande.COMMUNE,
                "draft": {
                    "service": "service_plomberie", "service_name": "Plomberie",
                    "specialty_code": "fuites", "specialty_name": "Fuites d'eau",
                    "specialty_modes": ["sur_place", "a_distance"], "mode": "a_distance",
                    "urgent": False, "commune": "Limete", "place_type": "house",
                    "latitude": GOMBE[0], "longitude": GOMBE[1], "landmark": LANDMARK,
                },
            })
            assert _choices(await plumbing.tap("com:Gombe")) == ["m:cur:USD", "m:cur:CDF", demande.BACK]
            await plumbing.tap("m:cur:USD")
            recap = (await plumbing.say(DESCRIPTION))[-1]
            assert "Commune" not in recap.text and LANDMARK not in recap.text
            assert "NXH-0001" in (await plumbing.tap(demande.CONFIRM))[0].text

    run(scenario)
    (mission,) = _missions(plumbing.main)
    assert (mission.commune, mission.place_type, mission.destination_latitude, mission.destination_landmark) == (
        None, None, None, None,
    )
