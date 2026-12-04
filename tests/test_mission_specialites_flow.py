"""Demande Telegram avec spécialité, façon d'intervenir et type de lieu (Ben,
04/12) : le client choisit parmi les spécialités publiées ; à distance,
aucun lieu n'est demandé ; une spécialité absente de la liste part à
l'équipe, sans mission ni prestataire prévenu ni paiement.

Le backend reste seul juge : quand le catalogue a changé depuis sa lecture,
son refus fait relire le catalogue et choisir de nouveau, sans rien perdre.
"""

import asyncio

import pytest

from messages import get_message
from telegram_bot import backend_client, catalogue, mission
from tests.test_mission_destination_flow import AnsweringMessageObject, ChatMessage
from tests.test_mission_flow_extraction import DummyBot, DummyCallback, DummyState, _mission_request

CLIENT = 900


def _buttons(markup):
    return [button.callback_data for row in markup.inline_keyboard for button in row]


@pytest.fixture
def plumbing(live_backend, monkeypatch):
    """Deux spécialités publiées : « fuites » (sur place ou à distance) et
    « debouchage » (sur place seulement). Le bot les lit comme au démarrage."""
    from backend.app import ledger, specialties

    live_backend.grant_admin(1)
    with live_backend.database.SessionLocal() as db:
        admin = ledger.account_id_for(db, ledger.TELEGRAM, 1)
        for code, modes, names in (
            ("fuites", ["sur_place", "a_distance"], {"fr": "Fuites", "ln": "Mai", "en": "Leaks"}),
            ("debouchage", ["sur_place"], {"fr": "Débouchage", "ln": "Kofungola", "en": "Unblocking"}),
        ):
            specialties.publish(db, admin_account_id=admin, service_key="service_plomberie", code=code,
                                names=names, position=1, is_active=True, modes=modes, diagnostic="requis")
        db.commit()
    monkeypatch.setitem(catalogue._SOURCE, "base_url", backend_client.BACKEND_BASE_URL)
    monkeypatch.setitem(catalogue._SOURCE, "headers", backend_client.BACKEND_AUTH_HEADERS)
    asyncio.run(catalogue.refresh(force=True))
    assert [item["code"] for item in catalogue.specialties_of("service_plomberie")] == ["debouchage", "fuites"]
    live_backend.client(CLIENT, first_name="Cliente")
    return live_backend


def _with_specialties(live_backend, telegram_id, choices, communes=("Gombe",)):
    from backend.app import ledger, profils

    live_backend.provider(telegram_id, communes=communes)
    with live_backend.database.SessionLocal() as db:
        account_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id)
        profils.set_provider_specialties(db, account_id, [
            {"service_key": "service_plomberie", "specialty_code": code, "modes": modes, "place_types": places}
            for code, modes, places in choices
        ])
        db.commit()


def _press(handler, state, data, message=None):
    callback = DummyCallback(CLIENT, data=data, bot=DummyBot())
    callback.message = message or AnsweringMessageObject()
    asyncio.run(handler(callback, state))
    return callback


def test_a_service_with_specialties_asks_which_one_first(plumbing):
    state = DummyState(data={"language": "fr"})
    callback = _press(mission.service_selectionne, state, "service_plomberie")

    assert callback.message.edited_text == get_message("choose_specialty", "fr", service=catalogue.service_label("service_plomberie"))
    assert state._data["specialty_code"] is None

    # Sans spécialité publiée, rien ne change : l'urgence vient tout de suite.
    other = DummyState(data={"language": "fr"})
    callback = _press(mission.service_selectionne, other, "service_nettoyage")
    assert callback.message.edited_text == get_message("is_urgent", "fr", service=catalogue.service_label("service_nettoyage"))


def test_the_specialty_list_offers_the_missing_one_and_the_way_back(plumbing):
    from telegram_bot.keyboards import clavier_specialites

    assert _buttons(clavier_specialites("service_plomberie", "fr")) == [
        "req_sp:debouchage", "req_sp:fuites", "req_sp_missing", "client_demande",
    ]


def test_an_on_site_only_specialty_goes_straight_to_the_place_type(plumbing):
    state = DummyState(data={"language": "fr", "service": "service_plomberie"})
    callback = _press(mission.specialite_choisie, state, "req_sp:debouchage")

    assert state._data["mode"] == "sur_place"
    assert callback.message.edited_text == get_message("choose_place_type", "fr")

    callback = _press(mission.type_lieu_choisi, state, "req_place:apartment")
    assert state._data["place_type"] == "apartment"
    assert callback.message.edited_text.startswith("✅")  # urgence


def test_every_building_type_is_offered_to_the_client_including_industrial_sites(plumbing):
    """Ben, 04/12 : le client voit aussi « Site industriel » ; un type inconnu
    (ancien bouton) ne fait rien."""
    from telegram_bot.keyboards import clavier_types_lieu

    assert _buttons(clavier_types_lieu("fr"))[:5] == [
        "req_place:house", "req_place:apartment", "req_place:office", "req_place:shop", "req_place:industrial_site",
    ]
    state = DummyState(data={"language": "fr", "service": "service_plomberie", "specialty_code": "debouchage", "mode": "sur_place"})
    _press(mission.type_lieu_choisi, state, "req_place:hangar")
    assert state._data.get("place_type") is None
    _press(mission.type_lieu_choisi, state, "req_place:industrial_site")
    assert state._data["place_type"] == "industrial_site"


def test_a_remote_request_never_asks_for_the_place(plumbing):
    state = DummyState(data={"language": "fr", "service": "service_plomberie"})
    callback = _press(mission.specialite_choisie, state, "req_sp:fuites")
    assert callback.message.edited_text == get_message("choose_mode", "fr", specialty="Fuites")

    _press(mission.mode_choisi, state, "req_mode:a_distance")
    assert state._data["mode"] == "a_distance" and state._data["place_type"] is None

    callback = _press(mission.commune_selectionnee, state, "commune_gombe")
    text, _markup = callback.message.answers[-1]
    assert text == get_message("choose_currency", "fr")
    assert "_state" not in state._data, "aucune position demandée"


def test_a_mode_the_specialty_does_not_offer_is_ignored(plumbing):
    state = DummyState(data={"language": "fr", "service": "service_plomberie", "specialty_code": "debouchage"})
    _press(mission.mode_choisi, state, "req_mode:a_distance")
    assert state._data.get("mode") is None


def test_an_old_specialty_button_does_nothing(plumbing):
    state = DummyState(data={"language": "fr"})
    callback = _press(mission.specialite_choisie, state, "req_sp:fuites")
    assert callback.message.edited_text is None and state._data == {"language": "fr"}


def test_the_on_site_request_reaches_only_the_matching_providers(plumbing):
    _with_specialties(plumbing, 901, [("debouchage", ["sur_place"], ["apartment"])])
    _with_specialties(plumbing, 902, [("debouchage", ["sur_place"], ["office"])])
    _with_specialties(plumbing, 903, [("fuites", ["sur_place"], ["apartment"])])
    plumbing.sent.clear()
    data = _mission_request(specialty_code="debouchage", mode="sur_place", place_type="apartment")

    asyncio.run(mission.mission_confirmer(DummyCallback(CLIENT, data="mission_confirmer", bot=DummyBot()), DummyState(data=data)))

    saved = plumbing.mission(1)
    assert (saved.specialty_code, saved.mode, saved.place_type) == ("debouchage", "sur_place", "apartment")
    assert [chat_id for chat_id, _ in plumbing.sent] == [901]
    assert "Sur place · appartement" in plumbing.sent[0][1]


def test_the_remote_request_has_no_place_and_reaches_remote_providers(plumbing):
    _with_specialties(plumbing, 901, [("fuites", ["a_distance"], [])], communes=("Limete",))
    _with_specialties(plumbing, 902, [("fuites", ["sur_place"], ["house"])])
    plumbing.sent.clear()
    data = _mission_request(specialty_code="fuites", mode="a_distance", destination_latitude=None,
                            destination_longitude=None, destination_landmark=None)

    asyncio.run(mission.mission_confirmer(DummyCallback(CLIENT, data="mission_confirmer", bot=DummyBot()), DummyState(data=data)))

    saved = plumbing.mission(1)
    assert (saved.mode, saved.place_type, saved.destination_landmark) == ("a_distance", None, None)
    assert [chat_id for chat_id, _ in plumbing.sent] == [901]


def test_the_recap_names_the_specialty_and_leaves_out_a_remote_place():
    catalogue.SPECIALTIES["service_plomberie"] = [{"code": "fuites", "names": {"fr": "Fuites", "ln": "Mai", "en": "Leaks"}, "modes": ["sur_place", "a_distance"], "sheet": None}]
    try:
        remote = mission.format_recap(_mission_request(specialty_code="fuites", mode="a_distance", destination_landmark=None))
        assert "Spécialité : <b>Fuites</b>" in remote and "Intervention : <b>À distance</b>" in remote
        assert "Repère" not in remote
        on_site = mission.format_recap(_mission_request(specialty_code="fuites", mode="sur_place", place_type="house"))
        assert "Intervention : <b>Sur place · maison</b>" in on_site
        assert "Repère : <b>Portail bleu après la poste</b>" in on_site
    finally:
        catalogue.SPECIALTIES.pop("service_plomberie")


def test_a_stale_catalogue_is_reread_and_the_client_chooses_again(plumbing):
    """Le bot ne connaissait pas encore les spécialités : le backend refuse,
    le bot relit le catalogue et redemande la spécialité ; la commune, le
    lieu et la description sont gardés et le récapitulatif revient."""
    _with_specialties(plumbing, 901, [("debouchage", ["sur_place"], ["house"])])
    catalogue.SPECIALTIES.clear()
    state = DummyState(data=_mission_request())
    message = AnsweringMessageObject()

    callback = _press(mission.mission_confirmer, state, "mission_confirmer", message)

    assert plumbing.mission(1) is None, "rien n'est créé"
    assert callback.message.edited_text == get_message("choose_specialty", "fr", service=catalogue.service_label("service_plomberie"))
    assert catalogue.specialties_of("service_plomberie"), "catalogue relu"

    _press(mission.specialite_choisie, state, "req_sp:debouchage", message)
    _press(mission.type_lieu_choisi, state, "req_place:house", message)
    assert message.edited_text == mission.format_recap(state._data)
    assert state._data["commune"] == "Gombe" and state._data["description"] == "Fuite d'eau"

    asyncio.run(mission.mission_confirmer(DummyCallback(CLIENT, data="mission_confirmer", bot=DummyBot()), state))
    assert plumbing.mission(1).specialty_code == "debouchage"


def test_a_missing_specialty_goes_to_the_team_once(plumbing):
    from backend.app.models import BotMission, ClientServiceRequest

    _with_specialties(plumbing, 901, [("fuites", ["sur_place"], ["house"])])
    plumbing.sent.clear()
    state = DummyState(data={"language": "fr", "service": "service_plomberie"})
    callback = _press(mission.specialite_manquante, state, "req_sp_missing")
    assert callback.message.edited_text == get_message("missing_specialty_name_prompt", "fr")

    asyncio.run(mission.specialite_manquante_nom(ChatMessage(CLIENT, text="x"), state))
    assert state._data["_state"] == mission.ClientNeed.specialty_name, "nom trop court : redemandé"
    asyncio.run(mission.specialite_manquante_nom(ChatMessage(CLIENT, text="  Chauffe-eau   solaire "), state))
    kept = dict(state._data)
    answer = ChatMessage(CLIENT, text="Poser un chauffe-eau solaire sur le toit, à Gombe")
    asyncio.run(mission.specialite_manquante_besoin(answer, state))
    assert answer.answers[-1][0].startswith("✅")

    # Réponse perdue, même message renvoyé : le même besoin, pas un second.
    again = DummyState(data=kept)
    asyncio.run(mission.specialite_manquante_besoin(ChatMessage(CLIENT, text="Poser un chauffe-eau solaire sur le toit, à Gombe"), again))

    with plumbing.database.SessionLocal() as db:
        requests = db.query(ClientServiceRequest).all()
        assert [(r.service_key, r.requested_specialty) for r in requests] == [("service_plomberie", "Chauffe-eau solaire")]
        assert db.query(BotMission).count() == 0
    assert plumbing.sent == [], "aucun prestataire prévenu"


# --- Fiche « i » d'une spécialité ----------------------------------------------

SHEET = {
    "fr": {"description": "Trouver et réparer la fuite.", "included": ["Recherche de la fuite"], "excluded": ["Carrelage"]},
    "en": {"description": "Find and fix the leak.", "included": ["Finding the leak"], "excluded": []},
}


@pytest.fixture
def with_sheet(plumbing):
    from backend.app import specialty_sheets

    with plumbing.database.SessionLocal() as db:
        specialty_sheets.publish(db, "service_plomberie", "fuites", "2026-12-04.3", SHEET)
        db.commit()
    asyncio.run(catalogue.refresh(force=True))
    return plumbing


def test_the_client_can_read_a_sheet_then_choose_it(with_sheet):
    from telegram_bot.keyboards import clavier_specialites

    assert "req_si_list" in _buttons(clavier_specialites("service_plomberie", "fr"))
    state = DummyState(data={"language": "fr", "service": "service_plomberie"})
    callback = _press(mission.fiches_specialites, state, "req_si_list")
    # Seules les spécialités qui ont une fiche sont proposées.
    assert _buttons(callback.message.edited_markup) == ["req_si:fuites", "req_si_back"]

    callback = _press(mission.fiche_specialite, state, "req_si:fuites")
    text = callback.message.edited_text
    assert "Trouver et réparer la fuite." in text and "Recherche de la fuite" in text and "Carrelage" in text
    assert _buttons(callback.message.edited_markup) == ["req_sp:fuites", "req_si_back"]

    # Anglais : sa propre fiche ; « Non inclus » vide n'est pas affiché.
    english = _press(mission.fiche_specialite, DummyState(data={"language": "en", "service": "service_plomberie"}), "req_si:fuites")
    assert "Find and fix the leak." in english.message.edited_text and "Not included" not in english.message.edited_text
    # Lingala pas encore publié : la fiche française est montrée.
    lingala = _press(mission.fiche_specialite, DummyState(data={"language": "ln", "service": "service_plomberie"}), "req_si:fuites")
    assert "Trouver et réparer la fuite." in lingala.message.edited_text

    _press(mission.specialite_choisie, state, "req_sp:fuites")
    assert (state._data["specialty_code"], state._data["sheet_version"]) == ("fuites", "2026-12-04.3")

    back = _press(mission.retour_specialites, state, "req_si_back")
    assert back.message.edited_text == get_message("choose_specialty", "fr", service=catalogue.service_label("service_plomberie"))


def test_the_request_keeps_a_copy_of_the_sheet_the_client_saw(with_sheet):
    _with_specialties(with_sheet, 901, [("fuites", ["sur_place"], ["house"])])
    data = _mission_request(specialty_code="fuites", mode="sur_place", place_type="house", sheet_version="2026-12-04.3")
    asyncio.run(mission.mission_confirmer(DummyCallback(CLIENT, data="mission_confirmer", bot=DummyBot()), DummyState(data=data)))
    assert with_sheet.mission(1).specialty_sheet == {"version": "2026-12-04.3", "content": SHEET}


def test_a_new_sheet_version_makes_the_client_choose_again(with_sheet):
    """Une nouvelle version publiée pendant la demande : le backend refuse,
    le bot relit le catalogue et redemande la spécialité (rien n'est créé)."""
    from backend.app import specialty_sheets

    with with_sheet.database.SessionLocal() as db:
        specialty_sheets.publish(db, "service_plomberie", "fuites", "2026-12-04.4", SHEET)
        db.commit()
    state = DummyState(data=_mission_request(specialty_code="fuites", mode="sur_place", place_type="house", sheet_version="2026-12-04.3"))
    callback = _press(mission.mission_confirmer, state, "mission_confirmer")
    assert with_sheet.mission(1) is None
    assert callback.message.edited_text == get_message("choose_specialty", "fr", service=catalogue.service_label("service_plomberie"))
    assert catalogue.sheet("service_plomberie", "fuites")["version"] == "2026-12-04.4"
    assert state._data["sheet_version"] is None
