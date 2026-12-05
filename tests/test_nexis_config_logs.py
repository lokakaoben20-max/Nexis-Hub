"""Configuration vérifiée au démarrage (nexis_config.py) et journaux masqués
(nexis_logs.py)."""

import io
import json
import logging

import pytest

import nexis_config
import nexis_logs

SECRET = "s" * 40

ARGENT = {
    "COLLECTION_FEE_RATE": "0.025",
    "PAYOUT_FEE_RATE": "0.01",
    **{f"{p}_{d}": "1" for p in nexis_config.MONTANTS_PAR_DEVISE for d in nexis_config.DEVISES},
}


@pytest.fixture
def env(monkeypatch):
    for nom in list(ARGENT) + [v for role in nexis_config.ROLES.values() for v in role] + [
        "APP_ENV", "WEBHOOK_URL", "MINI_APP_URL", "WEBHOOK_SECRET_TOKEN", "FILES_DIR", *nexis_config.EXPEDITEUR_WHATSAPP,
    ]:
        monkeypatch.delenv(nom, raising=False)

    def poser(**valeurs):
        for nom, valeur in valeurs.items():
            monkeypatch.setenv(nom, valeur)

    return poser


def _backend_complet(env, app_env="production", passerelle="flexpay"):
    env(
        APP_ENV=app_env,
        DATABASE_URL="postgresql+psycopg://u@h/nexis",
        BACKEND_API_KEY_TELEGRAM=SECRET,
        APP_CODE_HMAC_KEY=SECRET,
        BOT_TOKEN="123:abc",
        PAYMENT_GATEWAY=passerelle,
        FILES_BUCKET="nexis-test-fichiers",
        FILES_ENCRYPTION_KEY="A" * 43 + "=",
        PRESENCE_CODE_KEY=SECRET,
        **ARGENT,
    )


def test_rien_n_est_impose_en_developpement(env):
    assert nexis_config.problemes("backend") == []
    assert nexis_config.verifier("bot") == "developpement"


def test_un_environnement_inconnu_est_refuse(env):
    env(APP_ENV="prod")
    with pytest.raises(nexis_config.ConfigurationInvalide, match="APP_ENV"):
        nexis_config.verifier("backend")


def test_un_backend_complet_demarre_en_production(env):
    _backend_complet(env)
    assert nexis_config.verifier("backend") == "production"


def test_en_production_aucun_reglage_d_argent_ne_prend_de_valeur_par_defaut(env):
    _backend_complet(env)
    env(PAYOUT_MINIMUM_CDF="", COLLECTION_FEE_RATE="0.5", PAYOUT_FEE_RATE="abc")
    erreurs = nexis_config.problemes("backend")
    assert "PAYOUT_MINIMUM_CDF manquant" in erreurs
    assert "COLLECTION_FEE_RATE hors limites" in erreurs
    assert "PAYOUT_FEE_RATE n'est pas un nombre" in erreurs


def test_les_photos_exigent_un_bucket_et_une_cle_de_32_octets(env):
    _backend_complet(env)
    env(FILES_ENCRYPTION_KEY="trop-courte")
    assert any("FILES_ENCRYPTION_KEY doit être 32 octets" in erreur for erreur in nexis_config.problemes("backend"))
    env(FILES_BUCKET="", FILES_ENCRYPTION_KEY="")
    erreurs = nexis_config.problemes("backend")
    assert {"FILES_BUCKET manquant", "FILES_ENCRYPTION_KEY manquant"} <= set(erreurs)


def test_heberge_les_photos_ne_vont_jamais_sur_le_disque_de_l_instance(env):
    _backend_complet(env)
    env(FILES_DIR="/var/nexis/fichiers")
    assert any("FILES_DIR ne sert qu'en développement" in erreur for erreur in nexis_config.problemes("backend"))


def test_toutes_les_erreurs_sont_donnees_d_un_coup_sans_les_valeurs(env):
    env(APP_ENV="production", BACKEND_API_KEY_TELEGRAM="court-et-secret", DATABASE_URL="sqlite:///x.db")
    with pytest.raises(nexis_config.ConfigurationInvalide) as erreur:
        nexis_config.verifier("backend")
    texte = str(erreur.value)
    assert "BACKEND_API_KEY_TELEGRAM trop court" in texte
    assert "DATABASE_URL doit viser Postgres" in texte
    assert "BOT_TOKEN manquant" in texte
    assert "court-et-secret" not in texte and "x.db" not in texte


def test_l_ancien_reglage_admin_est_refuse_hors_developpement(env):
    """Les admins sont en base : un ADMIN_TELEGRAM_ID oublié ferait croire
    que cette personne est admin alors que plus rien ne le lit."""
    _backend_complet(env)
    env(ADMIN_TELEGRAM_ID="42")
    for role in ("backend", "taches", "bot"):
        assert any(e.startswith("ADMIN_TELEGRAM_ID n'est plus utilisé") for e in nexis_config.problemes(role))


def test_paiement_simule_interdit_en_production_et_obligatoire_en_test(env):
    _backend_complet(env, passerelle="simulation")
    assert "PAYMENT_GATEWAY=simulation interdit en production" in nexis_config.problemes("taches")
    _backend_complet(env, app_env="test", passerelle="flexpay")
    assert any("simulation en test" in e for e in nexis_config.problemes("backend"))
    _backend_complet(env, app_env="test", passerelle="simulation")
    assert nexis_config.problemes("backend") == []


def test_le_bot_heberge_est_en_webhook_https_avec_secret(env):
    env(
        APP_ENV="test", BOT_TOKEN="123:abc", BACKEND_BASE_URL="http://backend.interne", BACKEND_API_KEY_TELEGRAM=SECRET,
        REDIS_URL="rediss://r", NEXIS_PUBLIC_URL="http://nexis.example.org", BOT_RUN_MODE="polling",
    )
    erreurs = nexis_config.problemes("bot")
    assert "BOT_RUN_MODE doit valoir webhook hors développement" in erreurs
    assert "NEXIS_PUBLIC_URL doit être en https" in erreurs
    env(BOT_RUN_MODE="webhook", NEXIS_PUBLIC_URL="https://nexis.example.org/app")
    erreurs = nexis_config.problemes("bot")
    assert "WEBHOOK_SECRET_TOKEN manquant" in erreurs
    assert "NEXIS_PUBLIC_URL : origine seule attendue (https://domaine, sans chemin)" in erreurs
    env(NEXIS_PUBLIC_URL="https://nexis.example.org", WEBHOOK_SECRET_TOKEN=SECRET)
    assert nexis_config.problemes("bot") == []


@pytest.mark.parametrize("ancienne", ["MINI_APP_URL", "WEBHOOK_URL"])
def test_les_anciennes_adresses_sont_refusees_pour_ne_jamais_viser_le_pc(env, monkeypatch, ancienne):
    _backend_complet(env)
    monkeypatch.setenv(ancienne, "https://nexishub.dpdns.org")
    assert f"{ancienne} n'est plus lue : remplace-la par NEXIS_PUBLIC_URL" in nexis_config.problemes("backend")


@pytest.mark.parametrize(
    "texte, interdit",
    [
        ("GET https://api.telegram.org/bot123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw/sendMessage", "AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"),
        ("contact partagé +243 812 345 678", "812 345 678"),
        ("numéro 0812345678 refusé", "0812345678"),
        ("payeur 243812345678", "243812345678"),
        ("intl +33 6 12 34 56 78", "6 12 34 56 78"),
        ("headers={'X-API-Key': 'cle-tres-secrete'}", "cle-tres-secrete"),
        ("Authorization: Bearer abc.def.ghi", "abc.def.ghi"),
        ("set_webhook secret_token=deadbeefcafe", "deadbeefcafe"),
    ],
)
def test_les_donnees_sensibles_sont_masquees(texte, interdit):
    assert interdit not in nexis_logs.masquer(texte)


@pytest.mark.parametrize(
    "texte",
    [
        "mission NXH-0042 payée 150.00 USD, intention 12",
        "relance le 2026-11-07 19:25:13 pour le prestataire 987654321",
        "Échec d'envoi de notification Telegram à 5123456789",
        "montant 125000000.00 CDF",
    ],
)
def test_dates_montants_et_identifiants_telegram_restent_lisibles(texte):
    assert nexis_logs.masquer(texte) == texte


def test_une_ligne_json_par_evenement_masquee_jusque_dans_l_exception(monkeypatch):
    sortie = io.StringIO()
    monkeypatch.setattr(nexis_logs.sys, "stdout", sortie)
    racine = logging.getLogger()
    avant = (list(racine.handlers), racine.level)
    try:
        nexis_logs.configurer("backend", json_=True)
        journal = logging.getLogger("nexis.test")
        journal.info("client %s", "+243812345678")
        try:
            raise RuntimeError("jeton 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw")
        except RuntimeError:
            journal.exception("échec")
    finally:
        racine.handlers[:], _ = avant
        racine.setLevel(avant[1])
    lignes = [json.loads(ligne) for ligne in sortie.getvalue().splitlines()]
    assert [ligne["severity"] for ligne in lignes] == ["INFO", "ERROR"]
    assert lignes[0]["service"] == "backend" and "812345678" not in lignes[0]["message"]
    assert "AAHdqTcv" not in lignes[1]["exception"]


EXPEDITEUR = {
    "WHATSAPP_ACCESS_TOKEN": "jeton-meta",
    "WHATSAPP_PHONE_NUMBER_ID": "100000000000001",
    "WHATSAPP_CALLBACK_KEY": SECRET,
}


def test_un_backend_sans_whatsapp_demarre(env):
    _backend_complet(env)
    assert nexis_config.problemes("backend") == []


def test_whatsapp_a_moitie_configure_est_refuse_dans_le_backend_et_les_taches(env, monkeypatch):
    _backend_complet(env)
    env(BACKEND_API_KEY_WHATSAPP="w" * 40, WHATSAPP_ACCESS_TOKEN="jeton-meta")
    erreurs = nexis_config.problemes("backend")
    assert "WhatsApp à moitié configuré : il manque WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_CALLBACK_KEY" in erreurs
    assert any("WhatsApp à moitié configuré" in erreur for erreur in nexis_config.problemes("taches"))
    env(**EXPEDITEUR)
    assert nexis_config.problemes("backend") == []
    assert nexis_config.problemes("taches") == []
    monkeypatch.delenv("BACKEND_API_KEY_WHATSAPP")
    env(WHATSAPP_CALLBACK_KEY="court")
    assert "WHATSAPP_CALLBACK_KEY trop court (au moins 32 caractères)" in nexis_config.problemes("backend")


def test_le_service_whatsapp_heberge_a_toute_sa_configuration(env, monkeypatch):
    for nom in nexis_config.ROLES["whatsapp"]:
        monkeypatch.delenv(nom, raising=False)
    env(APP_ENV="test")
    assert {f"{nom} manquant" for nom in nexis_config.ROLES["whatsapp"]} <= set(nexis_config.problemes("whatsapp"))
    env(
        WHATSAPP_APP_SECRET="secret-app",
        WHATSAPP_VERIFY_TOKEN="v" * 40,
        WHATSAPP_ACCESS_TOKEN="jeton-meta",
        WHATSAPP_PHONE_NUMBER_ID="100000000000001",
        BACKEND_BASE_URL="http://backend.interne",
        BACKEND_API_KEY_WHATSAPP="w" * 40,
        REDIS_URL="rediss://redis.interne:6378/0",
        NEXIS_BOT_USERNAME="@NexisHubTestBot",
        NEXIS_PUBLIC_URL="http://pas-https.example",
    )
    assert nexis_config.problemes("whatsapp") == ["NEXIS_PUBLIC_URL doit être en https"]
