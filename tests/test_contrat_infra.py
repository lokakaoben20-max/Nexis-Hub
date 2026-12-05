"""Le contrat lu par Terraform (infra/contrat_config.json) suit nexis_config.

Terraform (infra/modules/services/contrat.tf) refuse un plan où un service
n'a pas une variable que son processus exige. Ce test garantit que la liste
qu'il vérifie est bien celle du code.
"""

from pathlib import Path

import nexis_config

CONTRAT = Path(__file__).resolve().parent.parent / "infra" / "contrat_config.json"


def test_contrat_infra_a_jour():
    assert CONTRAT.read_text(encoding="utf-8") == nexis_config.contrat_json(), (
        "infra/contrat_config.json ne suit plus nexis_config.py : "
        "python -m nexis_config contrat > infra/contrat_config.json"
    )


def test_contrat_couvre_chaque_role_et_ses_reglages():
    contrat = nexis_config.contrat()
    assert set(contrat["roles"]) == set(nexis_config.ROLES)
    for role, requises in contrat["roles"].items():
        assert "APP_ENV" in requises
        assert set(nexis_config.ROLES[role]) <= set(requises)
    # Hébergé, le bot tourne en webhook : son secret est exigé.
    assert "WEBHOOK_SECRET_TOKEN" in contrat["roles"]["bot"]
    for role in nexis_config.ROLES_ARGENT:
        assert {"PAYOUT_MINIMUM_USD", "PAYOUT_MINIMUM_CDF", "COLLECTION_FEE_RATE"} <= set(contrat["roles"][role])


def test_presence_exigee_pour_le_backend_heberge(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.delenv("PRESENCE_CODE_KEY", raising=False)
    assert "PRESENCE_CODE_KEY manquant" in nexis_config.problemes("backend")
    monkeypatch.setenv("PRESENCE_CODE_KEY", "trop-courte")
    assert any(p.startswith("PRESENCE_CODE_KEY trop court") for p in nexis_config.problemes("backend"))
