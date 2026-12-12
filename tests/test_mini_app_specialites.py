"""Spécialités du prestataire dans la Mini App (Ben, 04/12) : à
l'inscription et dans « Mes spécialités ». La Mini App montre le catalogue
publié et transmet le choix ; le backend reste seul juge."""

from backend.tests import profils_de_test
from tests.test_mini_app import CLIENT_ID, _auth, _register, client  # noqa: F401

PLUMBING = [
    {"service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["sur_place", "a_distance"], "place_types": ["house"]},
]


def _publish(live_backend):
    from backend.app import ledger, specialties

    with live_backend.database.SessionLocal() as db:
        profils_de_test.admin(db, 1)
        admin = ledger.account_id_for(db, ledger.TELEGRAM, 1)
        for code, modes in (("fuites", ["sur_place", "a_distance"]), ("debouchage", ["sur_place"])):
            specialties.publish(db, admin_account_id=admin, service_key="service_plomberie", code=code,
                                names={"fr": code.capitalize(), "ln": code, "en": code}, position=1, is_active=True,
                                modes=modes, diagnostic="requis")
        db.commit()


def test_the_page_gets_the_published_specialties_and_the_places_a_provider_may_choose(client, live_backend):  # noqa: F811
    _publish(live_backend)
    page = client.get(f"/api/profile/{CLIENT_ID}", headers=_auth()).json()

    assert [item["code"] for item in page["specialties"]["service_plomberie"]] == ["debouchage", "fuites"]
    assert page["specialties"]["service_nettoyage"] == []
    assert page["provider_place_types"] == ["house", "apartment", "office", "shop"], "pas le site industriel"


def test_registration_sends_the_specialties_with_the_profile(client, live_backend):  # noqa: F811
    _publish(live_backend)
    response = _register(client, specialties=PLUMBING)

    assert response.status_code == 200, response.text
    assert response.json()["provider"]["specialties"] == PLUMBING


def test_registration_without_the_specialties_of_its_service_is_refused_with_a_code(client, live_backend):  # noqa: F811
    _publish(live_backend)
    response = _register(client)

    assert response.status_code == 400
    assert response.headers["X-Nexis-Code"] == "provider_specialty_required"
    assert live_backend.profile(CLIENT_ID)["provider"] is None, "rien n'est enregistré"


def test_my_specialties_are_replaced_in_one_go(client, live_backend):  # noqa: F811
    _publish(live_backend)
    assert _register(client, specialties=PLUMBING).status_code == 200
    chosen = [
        {"service_key": "service_plomberie", "specialty_code": "debouchage", "modes": ["sur_place"], "place_types": ["office"]},
    ]
    response = client.post(f"/api/provider/{CLIENT_ID}/specialties", json={"specialties": chosen}, headers=_auth())

    assert response.status_code == 200, response.text
    assert response.json()["provider"]["specialties"] == chosen


def test_cannot_change_another_providers_specialties(client, live_backend):  # noqa: F811
    response = client.post(f"/api/provider/{CLIENT_ID}/specialties", json={"specialties": []}, headers=_auth(CLIENT_ID + 1))
    assert response.status_code == 403


def test_an_industrial_site_needs_a_verified_company(client, live_backend):  # noqa: F811
    _publish(live_backend)
    assert _register(client, specialties=PLUMBING).status_code == 200
    chosen = [{**PLUMBING[0], "place_types": ["industrial_site"]}]
    response = client.post(f"/api/provider/{CLIENT_ID}/specialties", json={"specialties": chosen}, headers=_auth())
    assert response.headers["X-Nexis-Code"] == "verified_company_required"
