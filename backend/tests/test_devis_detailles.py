# ruff: noqa: F811  (fixtures pytest importées de test_whatsapp_missions)
"""Devis détaillés (décisions de Ben du 19/12/2026).

Un devis est une liste de lignes dont le serveur seul calcule le total ; la
commission porte sur tout le devis ; un devis est valable 72 heures ; un devis
envoyé ne change plus et se corrige par une nouvelle version, la précédente ne
pouvant plus être acceptée. Le paiement relit le total de la version acceptée.
"""

import uuid
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from backend.app import devis
from backend.tests.test_whatsapp_channel import BSUID, as_telegram, as_whatsapp, register
from backend.tests.test_whatsapp_missions import (  # noqa: F401
    PROVIDER,
    api,
    backend,
    create_on_whatsapp,
    request_body,
    verified_provider,
)

OTHER_PROVIDER = 8


def line(description="Main d'œuvre", unit_price="40", quantity=None):
    entry = {"description": description, "unit_price": unit_price}
    if quantity is not None:
        entry["quantity"] = quantity
    return entry


def quote_body(mission_id, lines=None, **fields):
    return {"mission_id": mission_id, "lines": lines or [line()], "currency": "USD", "delay_hours": 4, "message": "", **fields}


def content(lines=None, **fields):
    body = quote_body(0, lines, **fields)
    body.pop("mission_id")
    return body


def code(response):
    return response.json()["detail"]["code"]


def _wa_write():
    return {**as_whatsapp(BSUID), "Idempotency-Key": f"wamid.{uuid.uuid4().hex}"}


def _mission(api, backend, providers=(PROVIDER,), **fields):
    for telegram_id in providers:
        verified_provider(api, backend, telegram_id=telegram_id)
    register(api)
    return create_on_whatsapp(api, request_body(**fields)).json()["mission"]["mission_id"]


def _quote(api, mission_id, lines=None, provider=PROVIDER):
    response = api.post("/api/bot/quotes", json=quote_body(mission_id, lines), headers=as_telegram(provider))
    assert response.status_code == 200, response.json()
    return response.json()["quote"]


def _revise(api, quote_id, lines=None, provider=PROVIDER):
    return api.post(f"/api/bot/quotes/{quote_id}/revise", json=content(lines), headers=as_telegram(provider))


# --- Calcul : backend/app/devis.py ---------------------------------------------------


def test_each_line_is_rounded_to_the_cent_and_the_total_is_their_sum():
    computed = devis.compute(
        [
            {"description": "Main d'œuvre", "unit_price": "40"},
            {"description": "  Tuyau   PVC  ", "quantity": "2.5", "unit_price": "3.33"},
            {"description": "Robinets", "quantity": "2", "unit_price": "7.50"},
        ]
    )
    assert [(item.position, item.description, item.quantity, item.line_total) for item in computed.lines] == [
        (1, "Main d'œuvre", Decimal("1.00"), Decimal("40.00")),
        (2, "Tuyau PVC", Decimal("2.50"), Decimal("8.33")),  # 8,325 arrondi demi vers le haut
        (3, "Robinets", Decimal("2.00"), Decimal("15.00")),
    ]
    assert computed.total == Decimal("63.33")


@pytest.mark.parametrize(
    ("lines", "refusal", "position"),
    [
        ([], "quote_lines_empty", None),
        ([line()] * 31, "quote_too_many_lines", None),
        ([line(description="ab")], "quote_line_description", 1),
        ([line(), line(description="x" * 121)], "quote_line_description", 2),
        ([line(unit_price="10.005")], "quote_line_price", 1),
        ([line(unit_price="0")], "quote_line_price", 1),
        ([line(unit_price="-3")], "quote_line_price", 1),
        ([line(unit_price="NaN")], "quote_line_price", 1),
        ([line(unit_price=None)], "quote_line_price", 1),
        ([line(unit_price=True)], "quote_line_price", 1),
        ([line(quantity="0")], "quote_line_quantity", 1),
        ([line(quantity="1.234")], "quote_line_quantity", 1),
        ([line(quantity="100000.01")], "quote_line_quantity", 1),
        ([line(unit_price="999999999999.99"), line(unit_price="0.01")], "quote_total_too_large", None),
    ],
)
def test_an_impossible_line_is_refused_never_rounded(lines, refusal, position):
    with pytest.raises(devis.QuoteRefused) as error:
        devis.compute(lines)
    assert (error.value.code, error.value.line) == (refusal, position)


def test_the_commission_is_taken_on_the_whole_quote_materials_included():
    assert devis.summary(Decimal("63.33"), urgent=False) == {"total": "63.33", "commission": "6.33", "net": "57.00"}
    assert devis.summary(Decimal("63.33"), urgent=True) == {"total": "63.33", "commission": "9.50", "net": "53.83"}


# --- Envoi d'un devis ----------------------------------------------------------------


def test_the_server_computes_the_quote_and_shows_the_net_to_the_provider_only(api, backend):
    mission_id = _mission(api, backend)
    sent = _quote(api, mission_id, [line(), line("Robinets", "7.50", "2")])
    assert (sent["total"], sent["amount"], sent["version"], sent["reference"]) == ("55.00", 55.0, 1, f"NXH-{mission_id:04d}-D1")
    assert [entry["line_total"] for entry in sent["lines"]] == ["40.00", "15.00"]
    # Mission urgente : 15 % sur tout le devis.
    assert sent["provider_amounts"] == {"total": "55.00", "commission": "8.25", "net": "46.75"}
    valid_until = datetime.fromisoformat(sent["valid_until"])
    assert timedelta(hours=71, minutes=59) < valid_until - datetime.fromisoformat(sent["created_at"]) <= timedelta(hours=72)

    for_client = api.get(f"/api/bot/missions/{mission_id}/quotes", headers=as_whatsapp()).json()["quotes"][0]
    assert for_client["total"] == "55.00" and len(for_client["lines"]) == 2
    assert "provider_amounts" not in for_client
    assert "provider_amounts" not in api.get(f"/api/bot/quotes/{sent['id']}", headers=as_whatsapp()).json()["quote"]
    assert "provider_amounts" in api.get(f"/api/bot/quotes/{sent['id']}", headers=as_telegram(PROVIDER)).json()["quote"]


@pytest.mark.parametrize(
    "extra",
    [{"amount": 1}, {"total": "1.00"}],
)
def test_a_total_sent_by_a_channel_is_refused(api, backend, extra):
    mission_id = _mission(api, backend)
    response = api.post("/api/bot/quotes", json={**quote_body(mission_id), **extra}, headers=as_telegram(PROVIDER))
    assert response.status_code == 422
    with_line_total = quote_body(mission_id, [{**line(), "line_total": "1.00"}])
    assert api.post("/api/bot/quotes", json=with_line_total, headers=as_telegram(PROVIDER)).status_code == 422
    from backend.app.models import BotQuote

    with backend.database.SessionLocal() as db:
        assert db.query(BotQuote).count() == 0


def test_a_refused_line_names_its_position(api, backend):
    mission_id = _mission(api, backend)
    response = api.post(
        "/api/bot/quotes", json=quote_body(mission_id, [line(), line(unit_price="2.345")]), headers=as_telegram(PROVIDER)
    )
    assert (response.status_code, response.json()["detail"]) == (422, {"code": "quote_line_price", "line": 2})


def test_a_provider_sends_one_quote_per_mission_then_corrects_it(api, backend):
    mission_id = _mission(api, backend)
    _quote(api, mission_id)
    again = api.post("/api/bot/quotes", json=quote_body(mission_id), headers=as_telegram(PROVIDER))
    assert (again.status_code, code(again)) == (409, "already_quoted")


def test_two_providers_get_two_quote_numbers(api, backend):
    mission_id = _mission(api, backend, providers=(PROVIDER, OTHER_PROVIDER))
    first = _quote(api, mission_id)
    second = _quote(api, mission_id, provider=OTHER_PROVIDER)
    assert (first["reference"], second["reference"]) == (f"NXH-{mission_id:04d}-D1", f"NXH-{mission_id:04d}-D2")


def test_the_preview_computes_without_writing(api, backend):
    mission_id = _mission(api, backend)
    preview = api.post(
        "/api/bot/quotes/preview", json={"mission_id": mission_id, "lines": [line(), line("Tuyau", "3.33", "2.5")]},
        headers=as_telegram(PROVIDER),
    )
    assert preview.status_code == 200, preview.json()
    assert preview.json()["preview"]["provider_amounts"] == {"total": "48.33", "commission": "7.25", "net": "41.08"}
    assert preview.json()["preview"]["valid_hours"] == 72
    from backend.app.models import BotQuote

    with backend.database.SessionLocal() as db:
        assert db.query(BotQuote).count() == 0
    stranger = api.post("/api/bot/quotes/preview", json={"mission_id": mission_id, "lines": [line()]}, headers=as_telegram(9))
    assert stranger.status_code == 403


# --- Versions --------------------------------------------------------------------------


def test_a_corrected_quote_replaces_the_previous_version_which_can_no_longer_be_accepted(api, backend):
    mission_id = _mission(api, backend)
    first = _quote(api, mission_id)
    revised = _revise(api, first["id"], [line(), line("Robinets", "7.50", "2")])
    assert revised.status_code == 200, revised.json()
    second = revised.json()["quote"]
    assert (second["version"], second["replaces_quote_id"], second["reference"], second["total"]) == (
        2, first["id"], first["reference"], "55.00",
    )

    old = api.post(f"/api/bot/quotes/{first['id']}/accept", headers=_wa_write())
    assert (old.status_code, code(old)) == (409, "quote_replaced")
    refused = api.post(f"/api/bot/quotes/{first['id']}/reject", headers=_wa_write())
    assert (refused.status_code, code(refused)) == (409, "quote_replaced")
    accepted = api.post(f"/api/bot/quotes/{second['id']}/accept", headers=_wa_write())
    assert accepted.json()["quote"]["status"] == "accepted"

    statuses = {quote["version"]: quote["status"] for quote in api.get(f"/api/bot/missions/{mission_id}/quotes", headers=as_whatsapp()).json()["quotes"]}
    assert statuses == {1: "replaced", 2: "accepted"}, "la version remplacée reste dans l'historique"

    from backend.app import ledger

    with backend.database.SessionLocal() as db:
        client = ledger.account_id_for(db, ledger.WHATSAPP, BSUID)
        terms = ledger.funding_terms(db, mission_id, second["id"], client)
        assert ledger.payment_amounts(terms["amount"], terms["urgent"])["total"] == Decimal("55.00")
        with pytest.raises(ledger.MoneyError):
            ledger.funding_terms(db, mission_id, first["id"], client)


def test_the_client_is_told_about_the_new_version(api, backend):
    mission_id = _mission(api, backend)
    first = _quote(api, mission_id)
    second = _revise(api, first["id"]).json()["quote"]
    from backend.app.models import Notification

    with backend.database.SessionLocal() as db:
        notice = db.query(Notification).filter(Notification.event_key == f"quote_revised:{second['id']}").one()
    assert notice.message_key == "quote_revised_client"
    assert (notice.params["version"], notice.params["quote_number"]) == (2, 1)


def test_only_the_author_corrects_an_open_quote_and_at_most_five_versions(api, backend):
    mission_id = _mission(api, backend, providers=(PROVIDER, OTHER_PROVIDER))
    quote_id = _quote(api, mission_id)["id"]
    stranger = _revise(api, quote_id, provider=OTHER_PROVIDER)
    assert (stranger.status_code, code(stranger)) == (404, "quote_not_found")
    assert api.post(f"/api/bot/quotes/{quote_id}/revise", json=content(), headers=as_whatsapp()).status_code == 403

    for version in range(2, devis.MAX_VERSIONS + 1):
        response = _revise(api, quote_id)
        assert response.json()["quote"]["version"] == version
        stale = _revise(api, quote_id)
        assert (stale.status_code, code(stale)) == (409, "quote_not_revisable"), "une version remplacée ne se corrige plus"
        quote_id = response.json()["quote"]["id"]
    exhausted = _revise(api, quote_id)
    assert (exhausted.status_code, code(exhausted)) == (409, "quote_versions_exhausted")


def test_an_accepted_or_rejected_quote_is_never_corrected(api, backend):
    mission_id = _mission(api, backend, providers=(PROVIDER, OTHER_PROVIDER))
    accepted = _quote(api, mission_id)
    rejected = _quote(api, mission_id, provider=OTHER_PROVIDER)
    api.post(f"/api/bot/quotes/{accepted['id']}/accept", headers=_wa_write())
    for quote, provider in ((accepted, PROVIDER), (rejected, OTHER_PROVIDER)):
        response = _revise(api, quote["id"], provider=provider)
        assert (response.status_code, code(response)) == (409, "quote_not_revisable")


# --- Validité de 72 heures ---------------------------------------------------------------


def _age(backend, quote_id, hours):
    from backend.app.models import BotQuote

    with backend.database.SessionLocal() as db:
        quote = db.get(BotQuote, quote_id)
        quote.created_at -= timedelta(hours=hours)
        quote.valid_until -= timedelta(hours=hours)
        db.commit()


def test_a_quote_past_72_hours_is_refused_even_before_the_task_runs(api, backend):
    mission_id = _mission(api, backend)
    quote_id = _quote(api, mission_id)["id"]
    _age(backend, quote_id, 72)
    late = api.post(f"/api/bot/quotes/{quote_id}/accept", headers=_wa_write())
    assert (late.status_code, code(late)) == (409, "quote_expired")


def test_an_expired_quote_can_be_sent_again_as_a_new_version(api, backend):
    mission_id = _mission(api, backend)
    quote_id = _quote(api, mission_id)["id"]
    _age(backend, quote_id, 73)
    from backend.app import crud, tasks

    assert tasks.check_expired_quotes() == 1
    with backend.database.SessionLocal() as db:
        assert db.get(crud.BotMission, mission_id).status == "pending"
    renewed = _revise(api, quote_id)
    assert renewed.status_code == 200, renewed.json()
    with backend.database.SessionLocal() as db:
        assert db.get(crud.BotMission, mission_id).status == "quoted"
    assert api.post(f"/api/bot/quotes/{renewed.json()['quote']['id']}/accept", headers=_wa_write()).status_code == 200
