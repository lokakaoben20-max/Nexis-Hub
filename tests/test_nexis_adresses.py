"""Adresse publique unique (nexis_adresses.py) : toutes les adresses
publiques découlent de NEXIS_PUBLIC_URL, les anciennes variables sont
refusées même en développement."""

import pytest

import nexis_adresses


@pytest.fixture(autouse=True)
def propre(monkeypatch):
    for nom in (nexis_adresses.VARIABLE, *nexis_adresses.ANCIENNES):
        monkeypatch.delenv(nom, raising=False)


def test_toutes_les_adresses_viennent_de_la_meme_origine(monkeypatch):
    monkeypatch.setenv("NEXIS_PUBLIC_URL", "https://nexis.example.org/")
    assert nexis_adresses.site() == "https://nexis.example.org"
    assert nexis_adresses.mini_app() == "https://nexis.example.org/"
    assert nexis_adresses.webhook_telegram() == "https://nexis.example.org/webhook"
    assert nexis_adresses.page_conditions("cgu", "v2", "ln") == "https://nexis.example.org/conditions/cgu/v2?lang=ln"


def test_sans_adresse_publique_aucun_lien_n_est_invente():
    assert (nexis_adresses.site(), nexis_adresses.mini_app(), nexis_adresses.webhook_telegram()) == (None, None, None)
    assert nexis_adresses.page_conditions("cgu", "v1", "fr") is None


@pytest.mark.parametrize(
    "valeur",
    ["http://nexis.example.org", "https://nexis.example.org/app", "https://nexis.example.org/?vue=client", "nexis.example.org"],
)
def test_une_adresse_mal_formee_est_refusee(monkeypatch, valeur):
    monkeypatch.setenv("NEXIS_PUBLIC_URL", valeur)
    with pytest.raises(nexis_adresses.AdresseInvalide):
        nexis_adresses.site()


@pytest.mark.parametrize("ancienne", nexis_adresses.ANCIENNES)
def test_une_ancienne_variable_est_refusee_meme_en_developpement(monkeypatch, ancienne):
    monkeypatch.setenv("NEXIS_PUBLIC_URL", "https://nexis.example.org")
    monkeypatch.setenv(ancienne, "https://nexishub.dpdns.org")
    with pytest.raises(nexis_adresses.AdresseInvalide, match=f"{ancienne}.*NEXIS_PUBLIC_URL"):
        nexis_adresses.site()
