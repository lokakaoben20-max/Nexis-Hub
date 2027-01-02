"""Chaque service du catalogue a son pictogramme et sa couleur dans la Mini
App : sans eux, un service s'afficherait avec l'icône d'« Autre service »."""

import re
from pathlib import Path

from backend.app import catalogue_initial, catalogue_services_a_distance, catalogue_services_a_domicile, catalogue_services_complementaires

STATIC = Path(__file__).resolve().parents[1] / "mini_app" / "static"


def test_every_catalogue_service_has_its_own_icon_in_the_mini_app():
    script = (STATIC / "main.js").read_text(encoding="utf-8")
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    icons = dict(re.findall(r'^\s+(service_[a-z0-9_]+): \["(f-[a-z-]+)", "#[0-9A-F]{6}"\],$', script, re.M))
    keys = [service[0] for service in (
        *catalogue_initial.SERVICES,
        *catalogue_services_complementaires.SERVICES,
        *catalogue_services_a_distance.SERVICES,
        *catalogue_services_a_domicile.SERVICES,
    )]
    assert set(keys) <= set(icons)
    for key in keys:
        assert f'<symbol id="{icons[key]}"' in page
    others = [key for key in keys if key != "service_autre"]
    assert len({icons[key] for key in others}) == len(others)
