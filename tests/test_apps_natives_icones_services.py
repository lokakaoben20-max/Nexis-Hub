"""Chaque service du catalogue a son pictogramme dans les apps natives : sans
lui, l'app montrerait l'icône d'« Autre service ». Les images nommées doivent
exister des deux côtés (Android drawable-nodpi, iOS Pictogrammes.xcassets) : ce sont les
pictogrammes 3D rendus par outils/icones_3d/rendre.py."""

import re
import sys
from pathlib import Path

from backend.app import catalogue_initial, catalogue_services_a_distance, catalogue_services_a_domicile, catalogue_services_complementaires

RACINE = Path(__file__).resolve().parents[1]
KOTLIN = RACINE / "app_android/app/src/main/java/com/nexishub/app/ui/Pictogrammes.kt"
SWIFT = RACINE / "app_ios/NexisHub/Design/Pictogrammes.swift"
ANDROID = RACINE / "app_android/app/src/main/res/drawable-nodpi"
IOS = RACINE / "app_ios/NexisHub/Resources/Pictogrammes.xcassets"


def _ids():
    keys = [s[0] for s in (
        *catalogue_initial.SERVICES,
        *catalogue_services_complementaires.SERVICES,
        *catalogue_services_a_distance.SERVICES,
        *catalogue_services_a_domicile.SERVICES,
    )]
    return [k.removeprefix("service_") for k in keys]


def _icones(texte: str, motif: str) -> dict[str, str]:
    return dict(re.findall(motif, texte))


def _kotlin():
    return _icones(KOTLIN.read_text(encoding="utf-8"), r'"([a-z_]+)" to R\.drawable\.(service_3d_[a-z0-9_]+)')


def _swift():
    return _icones(SWIFT.read_text(encoding="utf-8"), r'"([a-z_]+)": "(service_3d_[a-z0-9_]+)"')


def test_android_a_l_icone_de_chaque_service():
    icones = _kotlin()
    for service in _ids():
        assert icones.get(service) == f"service_3d_{service}", service
        assert (ANDROID / f"service_3d_{service}.png").exists(), service


def test_ios_a_l_icone_de_chaque_service():
    icones = _swift()
    for service in _ids():
        assert icones.get(service) == f"service_3d_{service}", service
        assert (IOS / f"service_3d_{service}.imageset" / "icone.png").exists(), service


def test_une_seule_icone_par_service_la_meme_dans_les_deux_apps():
    """Décision de Ben du 2 janvier 2027 : une icône forte par service, qui
    ne change ni ne défile, et jamais la même pour deux services."""
    kt, sw = _kotlin(), _swift()
    assert kt == sw
    assert len(set(kt.values())) == len(kt)


def test_les_pictogrammes_3d_sont_complets_dans_les_deux_apps():
    sys.path.insert(0, str(RACINE / "outils" / "icones_3d"))
    try:
        import verifier
    finally:
        sys.path.pop(0)
    assert verifier.erreurs() == []
