"""Crée les pictogrammes de l'écran d'ouverture des apps natives.

Sur l'ouverture, Ben veut une seule grande icône posée sur un galet blanc qui
se déforme, sans le carré bleu clair des pictogrammes du catalogue (décision
du 2026-12-12, maquette « A · Galet »). Les icônes du catalogue ne changent
pas : ce script écrit des fichiers à part, ouverture_2d_<service>.png, à
partir de l'icône principale de chaque service.

Pour chaque pixel, le script retrouve la part de pictogramme et la part de
fond, en décomposant sa couleur entre le fond bleu clair et les deux bleus du
pictogramme (bleu foncé et bleu vif). La part de fond devient de la
transparence ; les bords lissés gardent leur douceur, sans liseré clair. Les
coins transparents des images du catalogue sont d'abord posés sur du blanc.

    python outils/pictogrammes_ouverture.py             # écrit les variantes
    python outils/pictogrammes_ouverture.py --verifier  # échoue si elles sont périmées

Source : app_android/app/src/main/res/drawable-nodpi/service_2d_*.png
(identiques aux images iOS de Pictogrammes.xcassets, vérifié ici).
L'ordre de défilement vit aussi dans les apps (Ouverture dans WelcomeFlow.swift,
OUVERTURE_ICONES dans Entry.kt) : garder les trois listes synchronisées.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RACINE = Path(__file__).resolve().parents[1]
ANDROID = RACINE / "app_android" / "app" / "src" / "main" / "res" / "drawable-nodpi"
IOS = RACINE / "app_ios" / "NexisHub" / "Resources" / "Pictogrammes.xcassets"

PREFIXE = "ouverture_2d_"

# Service et son icône principale, dans l'ordre où l'ouverture les montre.
SERVICES: dict[str, str] = {
    "plomberie": "service_2d_plomberie_tuyau",
    "electricite": "service_2d_electricite_eclair",
    "nettoyage": "service_2d_nettoyage_vaporisateur",
    "coiffure": "service_2d_coiffure_ciseaux",
    "climatisation": "service_2d_climatisation_flocon",
    "peinture": "service_2d_peinture_rouleau",
    "informatique": "service_2d_informatique_ordinateur_portable",
    "jardinage": "service_2d_jardinage_arrosoir",
    "demenagement": "service_2d_demenagement_camion",
}

# En dessous de cette opacité, un pixel est du bruit de compression du fond.
ALPHA_MIN = 0.12

# Opacité à partir de laquelle un pixel fait partie du corps du pictogramme.
# Les traits bleu moyen (le manche du rouleau) valent environ la moitié du
# bleu foncé sur le fond : le seuil reste en dessous pour les garder.
SEUIL_CORPS = 0.3


def _teintes(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fond bleu clair, bleu foncé et bleu vif de l'image."""
    pixels = rgb.reshape(-1, 3).astype(np.int32)
    couleurs, nombres = np.unique(pixels, axis=0, return_counts=True)
    rouge = couleurs[:, 0]
    # Fond : la couleur la plus fréquente qui n'est pas le blanc du tour.
    fond_candidats = (rouge > 150) & (rouge < 240)
    fond = couleurs[fond_candidats][np.argmax(nombres[fond_candidats])].astype(float)
    # Bleu foncé : rouge presque nul.
    fonce_c = rouge < 25
    fonce = np.average(couleurs[fonce_c], axis=0, weights=nombres[fonce_c])
    # Bleu vif : le pic de rouge le plus fréquent entre le foncé et le fond. Sa
    # teinte varie d'une image à l'autre (de 55 à 140 de rouge).
    rouges = pixels[:, 0]
    milieu = rouges[(rouges >= 25) & (rouges < fond[0] - 25)]
    vif = None
    if milieu.size >= 40:
        histo = np.bincount(milieu // 10)
        pic = int(np.argmax(histo)) * 10 + 5
        proches = pixels[np.abs(rouges - pic) <= 12]
        if histo.max() >= 40 and proches.size:
            vif = proches.mean(axis=0)
            # Un « bleu vif » aligné sur le foncé n'est que le bord lissé du
            # foncé : l'image n'a alors qu'un bleu.
            u, v = fonce - fond, vif - fond
            if (u @ v) / (np.linalg.norm(u) * np.linalg.norm(v)) > 0.985:
                vif = None
    return fond, fonce, vif


def _part(m: np.ndarray, d: np.ndarray) -> np.ndarray:
    """Somme des parts positives des couleurs de m (colonnes) dans les écarts d,
    par moindres carrés sous contrainte de positivité. Avec deux couleurs, la
    meilleure solution positive est soit la solution libre, soit l'une des deux
    couleurs seule."""
    def seule(colonne: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        x = np.clip(d @ colonne / (colonne @ colonne), 0, None)
        return x, np.linalg.norm(d - x[:, None] * colonne, axis=1)

    if m.shape[1] == 1:
        return seule(m[:, 0])[0]
    libre, *_ = np.linalg.lstsq(m, d.T, rcond=None)
    reste_libre = np.linalg.norm(d - (m @ libre).T, axis=1)
    x0, r0 = seule(m[:, 0])
    x1, r1 = seule(m[:, 1])
    total = np.where(r0 <= r1, x0, x1)
    positive = (libre >= 0).all(axis=0)
    meilleure = positive & (reste_libre <= np.minimum(r0, r1))
    return np.where(meilleure, libre.sum(axis=0), total)


def _dilate(masque: np.ndarray) -> np.ndarray:
    v = masque.copy()
    v[1:, :] |= masque[:-1, :]
    v[:-1, :] |= masque[1:, :]
    v[:, 1:] |= masque[:, :-1]
    v[:, :-1] |= masque[:, 1:]
    return v


def transparente(image: Image.Image) -> Image.Image:
    rgb = np.asarray(image.convert("RGB"), dtype=float)
    fond, fonce, vif = _teintes(rgb)
    blanc = np.array([255.0, 255.0, 255.0])
    h, w, _ = rgb.shape
    p = rgb.reshape(-1, 3)
    d = p - fond

    # Le dehors : le blanc autour du carré arrondi et son bord lissé, atteints
    # depuis le cadre de l'image sans traverser le fond bleu clair. Le blanc
    # d'un détail du pictogramme (une maison, une prise) est entouré de bleu :
    # il reste blanc.
    clair = rgb[..., 0] > fond[0] + 3
    dehors = np.zeros((h, w), dtype=bool)
    dehors[0, :], dehors[-1, :], dehors[:, 0], dehors[:, -1] = (
        clair[0, :], clair[-1, :], clair[:, 0], clair[:, -1])
    while True:
        suivant = _dilate(dehors) & clair
        if (suivant == dehors).all():
            break
        dehors = suivant

    # Part de pictogramme de chaque pixel : sa couleur décomposée entre le fond
    # et les couleurs du pictogramme. Plus clair que le fond, il contient du
    # blanc ; plus foncé, du bleu foncé et du bleu vif.
    plus_clair = p[:, 0] > fond[0] + 2
    bleus = [fonce - fond] + ([vif - fond] if vif is not None else [])
    a = np.zeros(len(p))
    a[~plus_clair] = _part(np.stack(bleus, axis=1), d[~plus_clair])
    a[plus_clair] = _part(np.stack([fonce - fond, blanc - fond], axis=1), d[plus_clair])
    a = np.clip(a, 0.0, 1.0)
    a[dehors.reshape(-1)] = 0.0
    a = np.where(a < ALPHA_MIN, 0.0, a).reshape(h, w)

    # Ne garder les pixels semi-transparents qu'au contact du pictogramme (le
    # lissage de ses bords) : le grain du fond ne doit pas laisser de trace.
    a = np.where(_dilate(a >= SEUIL_CORPS), a, 0.0)

    # Quelques images ont des restes d'objet hors du carré arrondi (sur le blanc
    # du tour) : seul ce qui est dans le carré appartient au pictogramme.
    proche_fond = np.abs(rgb - fond).max(axis=2) <= 8
    lignes = np.nonzero(proche_fond.sum(axis=1) >= 12)[0]
    colonnes = np.nonzero(proche_fond.sum(axis=0) >= 12)[0]
    carre = np.zeros_like(proche_fond)
    carre[lignes.min():lignes.max() + 1, colonnes.min():colonnes.max() + 1] = True
    a = np.where(carre, a, 0.0).reshape(-1)

    # Les jours du pictogramme (la fente d'un climatiseur, les lignes d'un
    # document, la maison sur le camion) sont de la couleur du fond, mais
    # enfermés par le pictogramme : ils en font partie et restent opaques, sinon
    # ils deviendraient des trous sombres en mode sombre. Le fond qui entoure le
    # pictogramme est celui qu'on atteint depuis le bord de l'image.
    # Le départ comprend une bande le long du carré : un liseré plus foncé au
    # bord du carré ne doit pas faire passer le fond pour un jour.
    libre = a.reshape(h, w) < SEUIL_CORPS
    interieur = np.zeros((h, w), dtype=bool)
    marge = 6
    interieur[lignes.min() + marge:lignes.max() + 1 - marge,
              colonnes.min() + marge:colonnes.max() + 1 - marge] = True
    autour = libre & ~interieur
    while True:
        suivant = _dilate(autour) & libre
        if (suivant == autour).all():
            break
        autour = suivant
    jours = (_dilate(libre & ~autour) & carre).reshape(-1)

    # Couleur sans le fond : p = a·couleur + (1 − a)·fond.
    sur = np.where(a > 0, a, 1.0)[:, None]
    couleur = (p - (1 - a)[:, None] * fond) / sur
    couleur[jours] = p[jours]
    a[jours] = 1.0
    rgba = np.concatenate([couleur, (a * 255)[:, None]], axis=1)
    rgba = np.clip(np.rint(rgba), 0, 255).astype(np.uint8).reshape(h, w, 4)
    rgba[rgba[..., 3] == 0, :3] = 0
    return Image.fromarray(rgba, "RGBA")


def _png(image: Image.Image) -> bytes:
    tampon = io.BytesIO()
    image.save(tampon, "PNG", optimize=True)
    return tampon.getvalue()


def _sur_blanc(chemin: Path) -> Image.Image:
    """Les coins des icônes du catalogue sont transparents : on les pose sur
    du blanc, que la décomposition reconnaît comme le dehors du carré."""
    image = Image.open(chemin).convert("RGBA")
    blanc = Image.new("RGBA", image.size, (255, 255, 255, 255))
    blanc.alpha_composite(image)
    return blanc


CONTENTS_IMAGE = {
    "images": [{"filename": "icone.png", "idiom": "universal"}],
    "info": {"author": "xcode", "version": 1},
    "properties": {"template-rendering-intent": "original"},
}


def attendus() -> dict[Path, bytes]:
    """Tous les fichiers que le script doit produire, avec leur contenu."""
    fichiers: dict[Path, bytes] = {}
    for service, nom in SERVICES.items():
        source = ANDROID / f"{nom}.png"
        ios = IOS / f"{nom}.imageset" / "icone.png"
        if not source.exists():
            raise SystemExit(f"{source.name} introuvable.")
        if not ios.exists() or ios.read_bytes() != source.read_bytes():
            raise SystemExit(f"{source.name} diffère entre Android et iOS.")
        png = _png(transparente(_sur_blanc(source)))
        fichiers[ANDROID / f"{PREFIXE}{service}.png"] = png
        dossier = IOS / f"{PREFIXE}{service}.imageset"
        fichiers[dossier / "icone.png"] = png
        fichiers[dossier / "Contents.json"] = (json.dumps(CONTENTS_IMAGE, indent=2) + "\n").encode()
    return fichiers


def _identique(chemin: Path, attendu: bytes) -> bool:
    """Les PNG se comparent par leurs pixels (l'encodage peut varier d'une
    version de Pillow à l'autre), à une unité près (arrondis de calcul)."""
    if chemin.suffix != ".png":
        return chemin.read_bytes() == attendu
    present = np.asarray(Image.open(chemin).convert("RGBA"), dtype=int)
    voulu = np.asarray(Image.open(io.BytesIO(attendu)).convert("RGBA"), dtype=int)
    return present.shape == voulu.shape and int(np.abs(present - voulu).max()) <= 1


def main(arguments: list[str]) -> int:
    fichiers = attendus()
    if "--verifier" in arguments:
        perimes = [str(c.relative_to(RACINE)) for c, v in fichiers.items()
                   if not c.exists() or not _identique(c, v)]
        orphelins = [str(c.relative_to(RACINE)) for c in ANDROID.glob(f"{PREFIXE}*.png")
                     if c not in fichiers]
        orphelins += [str(c.relative_to(RACINE)) for c in IOS.glob(f"{PREFIXE}*.imageset")
                      if c / "icone.png" not in fichiers]
        if perimes or orphelins:
            print("Pictogrammes d'ouverture à régénérer :", *perimes, *orphelins, sep="\n  ")
            print("Lancer : python outils/pictogrammes_ouverture.py")
            return 1
        print(f"{len(SERVICES)} pictogrammes d'ouverture à jour.")
        return 0
    for chemin, contenu in fichiers.items():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if not chemin.exists() or chemin.read_bytes() != contenu:
            chemin.write_bytes(contenu)
    print(f"{len(SERVICES)} pictogrammes d'ouverture écrits.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
