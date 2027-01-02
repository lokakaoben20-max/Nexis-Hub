"""Chaque service du catalogue a ses pictogrammes dans les apps natives : sans
eux, l'app montrerait l'icône d'« Autre service ». Les images nommées doivent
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


def _blocs(texte: str, motif: str) -> dict[str, list[str]]:
    return {
        service: re.findall(r"service_3d_[a-z0-9_]+", corps)
        for service, corps in re.findall(motif, texte, re.S)
    }


def test_android_a_les_pictogrammes_de_chaque_service():
    blocs = _blocs(KOTLIN.read_text(encoding="utf-8"), r'"([a-z_]+)" to listOf\((.*?)\)')
    for service in _ids():
        noms = blocs.get(service)
        assert noms, service
        for nom in noms:
            assert (ANDROID / f"{nom}.png").exists(), nom


def test_ios_a_les_pictogrammes_de_chaque_service():
    blocs = _blocs(SWIFT.read_text(encoding="utf-8"), r'"([a-z_]+)": \[(.*?)\]')
    for service in _ids():
        noms = blocs.get(service)
        assert noms, service
        for nom in noms:
            assert (IOS / f"{nom}.imageset" / "icone.png").exists(), nom


def test_les_deux_apps_ont_le_meme_tour():
    kt = _blocs(KOTLIN.read_text(encoding="utf-8"), r'"([a-z_]+)" to listOf\((.*?)\)')
    sw = _blocs(SWIFT.read_text(encoding="utf-8"), r'"([a-z_]+)": \[(.*?)\]')
    assert kt == {s: v for s, v in sw.items() if s in kt}


def test_les_pictogrammes_3d_sont_complets_dans_les_deux_apps():
    sys.path.insert(0, str(RACINE / "outils" / "icones_3d"))
    try:
        import verifier
    finally:
        sys.path.pop(0)
    assert verifier.erreurs() == []
