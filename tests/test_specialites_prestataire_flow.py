"""Spécialités du prestataire dans le bot Telegram (Ben, 04/12) : à
l'inscription, il coche plusieurs spécialités, comment il travaille et où ;
il ne reçoit ensuite que les demandes qui correspondent. Il les modifie dans
« 🔧 Mes spécialités », et il est prévenu quand son service en reçoit.
"""

import asyncio
import os

os.environ.setdefault("BOT_TOKEN", "123:ABC")

from messages import get_message  # noqa: E402
from telegram_bot import catalogue, registration  # noqa: E402
from telegram_bot import specialites_prestataire as specialites  # noqa: E402
from tests.test_mission_specialites_flow import plumbing  # noqa: E402,F401
from tests.test_registration_flow import DummyState, DummyUser  # noqa: E402

PROVIDER = 1210


class Screen:
    """Le message du bot : son texte et ses boutons, comme la personne les voit."""

    def __init__(self):
        self.text = None
        self.markup = None
        self.sent = []

    async def edit_text(self, text, parse_mode=None, reply_markup=None):
        self.text, self.markup = text, reply_markup

    async def edit_reply_markup(self, reply_markup=None):
        self.markup = reply_markup

    async def answer(self, text, parse_mode=None, reply_markup=None):
        self.sent.append(text)

    def buttons(self):
        return {button.callback_data: button.text for row in self.markup.inline_keyboard for button in row}


class Click:
    def __init__(self, data, screen, telegram_id=PROVIDER):
        self.from_user = DummyUser(telegram_id)
        self.data = data
        self.message = screen
        self.alert = None

    async def answer(self, text=None, show_alert=False):
        self.alert = text if show_alert else self.alert


def press(handler, state, data, screen):
    click = Click(data, screen)
    asyncio.run(handler(click, state))
    return click


def tick(state, screen, *data):
    for item in data:
        press(registration.cocher_specialite, state, item, screen)


FUITES = {"code": "fuites", "names": {"fr": "Fuites", "ln": "Mai", "en": "Leaks"}, "modes": ["sur_place", "a_distance"], "sheet": None}
CONSEIL = {"code": "conseil", "names": {"fr": "Conseil", "ln": "Toli", "en": "Advice"}, "modes": ["a_distance"], "sheet": None}


def test_the_choice_sent_keeps_only_what_each_specialty_allows():
    catalogue.SPECIALTIES["service_plomberie"] = [FUITES, CONSEIL]
    try:
        choice = specialites.empty_choice()
        for data in ("pspec:fuites", "pspec:conseil", "pmode:sur_place", "pplace:house", "pmode:a_distance"):
            choice = specialites.toggle("service_plomberie", choice, data)
        assert specialites.refusal("service_plomberie", choice, "fr") is None
        assert specialites.selections({"service_plomberie": choice}) == [
            {"service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["sur_place", "a_distance"], "place_types": ["house"]},
            {"service_key": "service_plomberie", "specialty_code": "conseil", "modes": ["a_distance"], "place_types": []},
        ]
        # Plus de « sur place » : plus de lieu, et « Conseil » reste possible.
        on_site_off = specialites.toggle("service_plomberie", choice, "pmode:sur_place")
        assert on_site_off["places"] == []
        # Seulement sur place : « Conseil » (à distance) ne peut pas suivre.
        remote_off = specialites.toggle("service_plomberie", choice, "pmode:a_distance")
        assert specialites.refusal("service_plomberie", remote_off, "fr") == get_message(
            "provider_specialty_mode_mismatch", "fr", specialty="Conseil",
        )
        assert specialites.toggle("service_plomberie", choice, "pplace:industrial_site") is None
        assert specialites.toggle("service_plomberie", choice, "pspec:disparue") is None
    finally:
        catalogue.SPECIALTIES.pop("service_plomberie")


def test_a_screen_refuses_an_incomplete_choice():
    catalogue.SPECIALTIES["service_plomberie"] = [FUITES]
    try:
        choice = specialites.empty_choice()
        assert specialites.refusal("service_plomberie", choice, "fr") == get_message("provider_specialty_choose_one", "fr")
        choice = specialites.toggle("service_plomberie", choice, "pspec:fuites")
        assert specialites.refusal("service_plomberie", choice, "fr") == get_message("provider_mode_choose_one", "fr")
        choice = specialites.toggle("service_plomberie", choice, "pmode:sur_place")
        assert specialites.refusal("service_plomberie", choice, "fr") == get_message("provider_place_choose_one", "fr")
    finally:
        catalogue.SPECIALTIES.pop("service_plomberie")


def _registration_state():
    return DummyState(data={
        "provider_phone": "+243800001210",
        "provider_full_name": "Plombier Spécialiste",
        "provider_services": ["service_plomberie", "service_nettoyage"],
        "language": "fr",
    })


def _finish_registration(state, screen):
    press(registration.choisir_commune_prestataire, state, "provider_commune_gombe", screen)
    press(registration.terminer_inscription_prestataire, state, "provider_communes_done", screen)
    state._data.update(provider_id_document_file_id="file_id", provider_selfie_file_id="file_selfie")
    press(registration.finaliser_inscription_prestataire, state, "provider_portfolio_done", screen)


def test_a_new_provider_chooses_several_specialties_and_receives_only_those(plumbing):  # noqa: F811
    state, screen = _registration_state(), Screen()
    press(registration.terminer_services_prestataire, state, "provider_services_done", screen)

    # Un seul écran : le nettoyage n'a pas de spécialité.
    assert screen.text == get_message("provider_choose_specialties", "fr",
                                      service=catalogue.service_label("service_plomberie"), position=1, total=1)
    assert "pplace:house" not in screen.buttons(), "les lieux viennent avec « sur place »"
    click = press(registration.valider_specialites, state, specialites.DONE, screen)
    assert click.alert == get_message("provider_specialty_choose_one", "fr")

    tick(state, screen, "pspec:fuites", "pspec:debouchage", "pmode:sur_place", "pplace:apartment")
    assert screen.buttons()["pspec:fuites"].startswith("✅")
    press(registration.valider_specialites, state, specialites.DONE, screen)
    assert screen.text == get_message("provider_choose_communes", "fr")

    _finish_registration(state, screen)
    provider = plumbing.profile(PROVIDER)["provider"]
    assert provider["status"] == "pending_verification"
    assert provider["specialties"] == [
        {"service_key": "service_plomberie", "specialty_code": "debouchage", "modes": ["sur_place"], "place_types": ["apartment"]},
        {"service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["sur_place"], "place_types": ["apartment"]},
    ]

    # Vérifié par l'équipe : il reçoit le débouchage en appartement, pas à distance.
    from backend.app import ledger

    with plumbing.database.SessionLocal() as db:
        from backend.tests import profils_de_test

        profils_de_test.verify(db, ledger.account_id_for(db, ledger.TELEGRAM, PROVIDER))
        db.commit()
    plumbing.sent.clear()
    from tests.test_mission_flow_extraction import DummyBot, DummyCallback, _mission_request
    from tests.test_mission_flow_extraction import DummyState as MissionState
    from telegram_bot import mission

    for key, fields in (
        ("a", {"specialty_code": "debouchage", "mode": "sur_place", "place_type": "apartment"}),
        ("b", {"specialty_code": "fuites", "mode": "a_distance", "destination_latitude": None,
               "destination_longitude": None, "destination_landmark": None}),
        ("c", {"specialty_code": "debouchage", "mode": "sur_place", "place_type": "office"}),
    ):
        data = _mission_request(creation_key=f"demande-{key}", **fields)
        asyncio.run(mission.mission_confirmer(DummyCallback(900, data="mission_confirmer", bot=DummyBot()), MissionState(data=data)))
    assert [plumbing.alerted(mission_id) for mission_id in (1, 2, 3)] == [[PROVIDER], [], []]


def test_a_stale_catalogue_at_the_end_of_registration_sends_back_to_the_choice(plumbing):  # noqa: F811
    """Le bot ne savait pas encore que la plomberie a des spécialités : le
    backend refuse l'inscription, le bot relit le catalogue, le prestataire
    choisit, et l'inscription repart avec ses documents."""
    saved = dict(catalogue.SPECIALTIES)
    catalogue.SPECIALTIES.clear()
    state, screen = _registration_state(), Screen()
    press(registration.terminer_services_prestataire, state, "provider_services_done", screen)
    assert screen.text == get_message("provider_choose_communes", "fr"), "rien à choisir, croyait le bot"

    _finish_registration(state, screen)
    assert plumbing.profile(PROVIDER)["provider"] is None, "rien n'est enregistré"
    assert catalogue.SPECIALTIES == saved, "catalogue relu"
    assert screen.sent[-1] == get_message("provider_specialties_changed", "fr")
    assert "pspec:fuites" in screen.buttons()

    tick(state, screen, "pspec:fuites", "pmode:a_distance")
    press(registration.valider_specialites, state, specialites.DONE, screen)

    provider = plumbing.profile(PROVIDER)["provider"]
    assert provider["specialties"] == [
        {"service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["a_distance"], "place_types": []},
    ]
    assert provider["communes"] == ["Gombe"]


def test_my_specialties_shows_the_saved_choice_and_replaces_it(plumbing):  # noqa: F811
    from tests.test_mission_specialites_flow import _with_specialties

    _with_specialties(plumbing, PROVIDER, [("fuites", ["sur_place"], ["house"])])
    state, screen = DummyState(), Screen()
    press(registration.modifier_specialites, state, "prest_specialties", screen)

    buttons = screen.buttons()
    assert buttons["pspec:fuites"].startswith("✅") and buttons["pspec:debouchage"].startswith("▫️")
    assert buttons["pplace:house"].startswith("✅")

    tick(state, screen, "pspec:debouchage", "pplace:office")
    press(registration.valider_specialites, state, specialites.DONE, screen)

    assert screen.text == get_message("provider_specialties_updated", "fr")
    assert plumbing.profile(PROVIDER)["provider"]["specialties"] == [
        {"service_key": "service_plomberie", "specialty_code": "debouchage", "modes": ["sur_place"], "place_types": ["house", "office"]},
        {"service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["sur_place"], "place_types": ["house", "office"]},
    ]


def test_my_specialties_without_any_specialty_service_says_so(plumbing):  # noqa: F811
    plumbing.provider(PROVIDER, services=("service_nettoyage",))
    state, screen = DummyState(), Screen()
    press(registration.modifier_specialites, state, "prest_specialties", screen)
    assert screen.text == get_message("provider_no_specialty_service", "fr")


def test_my_specialties_keeps_the_choice_when_the_backend_is_down():
    catalogue.SPECIALTIES["service_plomberie"] = [FUITES]
    try:
        choice = {"codes": ["fuites"], "modes": ["a_distance"], "places": []}
        state = DummyState(data={
            "language": "fr", "pspec_all": ["service_plomberie"], "pspec_services": ["service_plomberie"], "pspec_index": 0,
            "pspec_choices": {"service_plomberie": choice}, "pspec_purpose": "edit",
        })
        click = press(registration.valider_specialites, state, specialites.DONE, Screen())
        assert state.cleared is False and state._data["pspec_choices"]["service_plomberie"] == choice
        assert "indisponible" in click.alert
    finally:
        catalogue.SPECIALTIES.pop("service_plomberie")


def test_a_specialty_withdrawn_while_choosing_is_dropped_and_the_screen_shown_again():
    catalogue.SPECIALTIES["service_plomberie"] = [FUITES]
    try:
        state = DummyState(data={
            "language": "fr", "pspec_all": ["service_plomberie"], "pspec_services": ["service_plomberie"], "pspec_index": 0,
            "pspec_choices": {"service_plomberie": {"codes": ["fuites", "conseil"], "modes": ["a_distance"], "places": []}},
            "pspec_purpose": "edit",
        })
        screen = Screen()
        click = press(registration.valider_specialites, state, specialites.DONE, screen)
        assert click.alert == get_message("provider_specialties_changed", "fr")
        assert state._data["pspec_choices"]["service_plomberie"]["codes"] == ["fuites"]
        assert "pspec:conseil" not in screen.buttons()
    finally:
        catalogue.SPECIALTIES.pop("service_plomberie")


def test_the_provider_can_read_a_sheet_and_never_sees_industrial_sites(plumbing):  # noqa: F811
    """« ℹ️ Voir le détail d'une prestation » montre les fiches, puis revient
    à l'écran sans rien perdre. Le site industriel n'est jamais proposé à un
    particulier (réservé aux entreprises vérifiées)."""
    from backend.app import specialty_sheets

    sheet = {"fr": {"description": "Trouver la fuite.", "included": ["Recherche"], "excluded": ["Carrelage"]}}
    with plumbing.database.SessionLocal() as db:
        specialty_sheets.publish(db, "service_plomberie", "fuites", "v1", sheet)
        db.commit()
    asyncio.run(catalogue.refresh(force=True))

    state, screen = _registration_state(), Screen()
    press(registration.terminer_services_prestataire, state, "provider_services_done", screen)
    tick(state, screen, "pspec:fuites", "pmode:sur_place")
    assert "pplace:industrial_site" not in screen.buttons()
    assert "pplace:shop" in screen.buttons()

    press(registration.fiches_specialites_prestataire, state, specialites.INFO, screen)
    assert set(screen.buttons()) == {"psheet:fuites", specialites.BACK}
    press(registration.fiche_specialite_prestataire, state, "psheet:fuites", screen)
    assert "Trouver la fuite." in screen.text and "Carrelage" in screen.text
    press(registration.retour_ecran_specialites, state, specialites.BACK, screen)
    assert screen.buttons()["pspec:fuites"].startswith("✅"), "le choix en cours est gardé"
