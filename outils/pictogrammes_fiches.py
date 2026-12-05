"""Crée les variantes transparentes des pictogrammes de spécialités, réservées
aux fiches « i » des apps natives.

Les pictogrammes du catalogue (specialite_2d_*.png) portent leur fond : un
carré arrondi bleu clair sur blanc. Dans une fiche, Ben veut le pictogramme
bicolore seul, sur fond transparent (décision du 2026-12-04). Les icônes du
catalogue ne changent pas : ce script écrit des fichiers à part,
fiche_2d_*.png.

Pour chaque pixel, le script retrouve la part de pictogramme et la part de
fond, en décomposant sa couleur entre le fond bleu clair et les deux bleus du
pictogramme (bleu foncé et bleu vif). La part de fond devient de la
transparence ; les bords lissés gardent ainsi leur douceur, sans liseré
clair. Le blanc autour du carré n'a aucune part de bleu foncé : il devient
transparent.

Chaque variante a sa version pour le mode sombre (fonction sombre), au même
nom : drawable-night-nodpi sur Android, apparence « dark » de l'imageset sur
iOS. Le téléphone choisit seul la bonne version.

Les icônes en carré du catalogue (spécialités, services, étapes du parcours)
reçoivent aussi une version sombre au même nom (fonction tuile_sombre) : le
carré bleu clair sur blanc y devient un carré teinté discret. Les images
claires du catalogue ne changent jamais.

    python outils/pictogrammes_fiches.py           # écrit les variantes
    python outils/pictogrammes_fiches.py --verifier  # échoue si elles sont périmées

Source : app_android/app/src/main/res/drawable-nodpi/specialite_2d_*.png
(identiques aux images iOS de PictogrammesSpecialites.xcassets, vérifié ici).
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RACINE = Path(__file__).resolve().parents[1]
ANDROID = RACINE / "app_android" / "app" / "src" / "main" / "res" / "drawable-nodpi"
# Variante sombre : même nom de ressource, Android la choisit en mode sombre.
ANDROID_SOMBRE = RACINE / "app_android" / "app" / "src" / "main" / "res" / "drawable-night-nodpi"
IOS_CATALOGUE = RACINE / "app_ios" / "NexisHub" / "Resources" / "PictogrammesSpecialites.xcassets"
IOS_FICHES = RACINE / "app_ios" / "NexisHub" / "Resources" / "PictogrammesFiches.xcassets"

PREFIXE_SOURCE = "specialite_2d_"
PREFIXE_FICHE = "fiche_2d_"

# En dessous de cette opacité, un pixel est du bruit de compression du fond.
ALPHA_MIN = 0.12

# Mode sombre (choix de Ben, 05/12) : le bleu foncé du pictogramme se perd sur
# le fond sombre de l'app (#0B1424, contraste 2:1). Il devient le bleu de la
# charte en sombre, #2F7BFF (contraste 4,7:1), et le bleu vif s'éclaircit en
# #8ACBFF pour rester distinct de lui.
FONCE_SOMBRE = np.array([0x2F, 0x7B, 0xFF], dtype=float)
VIF_SOMBRE = np.array([0x8A, 0xCB, 0xFF], dtype=float)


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


def _sur_blanc(image: Image.Image) -> Image.Image:
    """Les icônes de services et du parcours ont des coins transparents : on
    les pose sur du blanc, comme celles des spécialités."""
    fond = Image.new("RGBA", image.size, (255, 255, 255, 255))
    fond.alpha_composite(image.convert("RGBA"))
    return fond.convert("RGB")


def transparente(image: Image.Image) -> Image.Image:
    rgb = np.asarray(_sur_blanc(image), dtype=float)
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
    a = np.where(_dilate(a >= 0.5), a, 0.0)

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
    libre = a.reshape(h, w) < 0.5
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


def _luminance(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def sombre(source: Image.Image, claire: Image.Image) -> Image.Image:
    """Variante pour le mode sombre de la variante transparente « claire ».

    Chaque pixel garde sa transparence ; sa couleur est décalée selon sa
    luminance : au niveau du bleu foncé, il prend tout le décalage vers
    FONCE_SOMBRE ; au niveau du bleu vif, celui vers VIF_SOMBRE ; entre les
    deux, un mélange. Plus clair que le bleu vif (les détails clairs), le
    décalage s'efface jusqu'au blanc, qui ne change pas.
    """
    _, fonce, vif = _teintes(np.asarray(_sur_blanc(source), dtype=float))
    rgba = np.asarray(claire, dtype=float).copy()
    c = rgba[..., :3]
    y = _luminance(c)
    yf = float(_luminance(fonce))
    if vif is None:
        w = np.clip((1.0 - y) / (1.0 - yf), 0.0, 1.0)[..., None]
        decalage = w * (FONCE_SOMBRE - fonce)
    else:
        yv = float(_luminance(vif))
        w = np.clip((yv - y) / (yv - yf), 0.0, 1.0)[..., None]
        t = np.clip((y - yv) / (1.0 - yv), 0.0, 1.0)[..., None]
        decalage = np.where(
            (y <= yv)[..., None],
            w * (FONCE_SOMBRE - fonce) + (1 - w) * (VIF_SOMBRE - vif),
            (1 - t) * (VIF_SOMBRE - vif),
        )
    rgba[..., :3] = np.where(rgba[..., 3:] > 0, c + decalage, 0)
    return Image.fromarray(np.clip(np.rint(rgba), 0, 255).astype(np.uint8), "RGBA")


# Carré des icônes en mode sombre : le bleu du thème sombre (#5B8CFF) à 16 %,
# posé sur le fond de l'écran, comme les autres surfaces teintées de l'app.
TUILE_SOMBRE = (0x5B, 0x8C, 0xFF, round(0.16 * 255))


def _carre(image: Image.Image) -> tuple[int, int, int, int]:
    """Bornes du carré arrondi bleu clair de l'icône du catalogue."""
    rgb = np.asarray(_sur_blanc(image), dtype=float)
    fond, _, _ = _teintes(rgb)
    proche = np.abs(rgb - fond).max(axis=2) <= 8
    lignes = np.nonzero(proche.sum(axis=1) >= 12)[0]
    colonnes = np.nonzero(proche.sum(axis=0) >= 12)[0]
    return colonnes.min(), lignes.min(), colonnes.max(), lignes.max()


def tuile_sombre(source: Image.Image) -> Image.Image:
    """Version mode sombre d'une icône du catalogue, au même format : le carré
    bleu clair sur blanc devient un carré teinté discret (TUILE_SOMBRE), et le
    pictogramme passe à sa variante éclaircie, à la même place."""
    claire = transparente(source)
    picto = sombre(source, claire)
    x0, y0, x1, y1 = _carre(source)
    echelle = 4
    w, h = source.size
    grande = Image.new("RGBA", (w * echelle, h * echelle), (0, 0, 0, 0))
    ImageDraw.Draw(grande).rounded_rectangle(
        (x0 * echelle, y0 * echelle, (x1 + 1) * echelle - 1, (y1 + 1) * echelle - 1),
        radius=round(0.24 * (x1 - x0 + 1) * echelle), fill=TUILE_SOMBRE)
    tuile = grande.resize((w, h), Image.LANCZOS)
    tuile.alpha_composite(picto)
    return tuile


def _png(image: Image.Image) -> bytes:
    tampon = io.BytesIO()
    image.save(tampon, "PNG", optimize=True)
    return tampon.getvalue()


CONTENTS_IMAGE = {
    "images": [
        {"filename": "icone.png", "idiom": "universal"},
        {
            "appearances": [{"appearance": "luminosity", "value": "dark"}],
            "filename": "icone-sombre.png",
            "idiom": "universal",
        },
    ],
    "info": {"author": "xcode", "version": 1},
    "properties": {"template-rendering-intent": "original"},
}
CONTENTS_CATALOGUE = {"info": {"author": "xcode", "version": 1}}


def attendus() -> dict[Path, bytes]:
    """Tous les fichiers que le script doit produire, avec leur contenu."""
    fichiers: dict[Path, bytes] = {
        IOS_FICHES / "Contents.json": (json.dumps(CONTENTS_CATALOGUE, indent=2) + "\n").encode(),
    }
    sources = sorted(ANDROID.glob(f"{PREFIXE_SOURCE}*.png"))
    if not sources:
        raise SystemExit("Aucun pictogramme de spécialité trouvé.")
    for source in sources:
        cle = source.stem.removeprefix(PREFIXE_SOURCE)
        ios = IOS_CATALOGUE / f"{source.stem}.imageset" / "icone.png"
        if not ios.exists() or ios.read_bytes() != source.read_bytes():
            raise SystemExit(f"{source.name} diffère entre Android et iOS.")
        claire = transparente(Image.open(source))
        png = _png(claire)
        png_sombre = _png(sombre(Image.open(source), claire))
        fichiers[ANDROID / f"{PREFIXE_FICHE}{cle}.png"] = png
        fichiers[ANDROID_SOMBRE / f"{PREFIXE_FICHE}{cle}.png"] = png_sombre
        dossier = IOS_FICHES / f"{PREFIXE_FICHE}{cle}.imageset"
        fichiers[dossier / "icone.png"] = png
        fichiers[dossier / "icone-sombre.png"] = png_sombre
        fichiers[dossier / "Contents.json"] = (json.dumps(CONTENTS_IMAGE, indent=2) + "\n").encode()
    fichiers.update(tuiles_sombres())
    return fichiers


# Icônes du catalogue en carré (spécialités, services, étapes du parcours) qui
# reçoivent une version sombre au même nom.
PREFIXES_TUILES = ("specialite_2d_", "service_2d_", "parcours_")
IOS_RESSOURCES = RACINE / "app_ios" / "NexisHub" / "Resources"


def tuiles_sombres() -> dict[Path, bytes]:
    """Version sombre des icônes en carré du catalogue (choix de Ben, 05/12).

    Android : même nom de ressource dans drawable-night-nodpi. iOS : image
    « <nom>-sombre.png » ajoutée à l'imageset avec l'apparence « dark ». L'image
    claire du catalogue ne change pas ; le téléphone choisit seul.
    """
    fichiers: dict[Path, bytes] = {}
    for prefixe in PREFIXES_TUILES:
        for source in sorted(ANDROID.glob(f"{prefixe}*.png")):
            dossiers = list(IOS_RESSOURCES.glob(f"*.xcassets/{source.stem}.imageset"))
            if len(dossiers) != 1:
                raise SystemExit(f"{source.stem} : imageset iOS introuvable ou en double.")
            dossier = dossiers[0]
            contenu = json.loads((dossier / "Contents.json").read_text())
            claires = [i for i in contenu["images"] if "appearances" not in i]
            if len(claires) != 1:
                raise SystemExit(f"{dossier.name} : une seule image claire attendue.")
            ios = dossier / claires[0]["filename"]
            if ios.read_bytes() != source.read_bytes():
                raise SystemExit(f"{source.name} diffère entre Android et iOS.")
            png = _png(tuile_sombre(Image.open(source)))
            nom_sombre = f"{ios.stem}-sombre.png"
            fichiers[ANDROID_SOMBRE / source.name] = png
            fichiers[dossier / nom_sombre] = png
            contenu["images"] = claires + [{
                "appearances": [{"appearance": "luminosity", "value": "dark"}],
                "filename": nom_sombre,
                "idiom": "universal",
            }]
            fichiers[dossier / "Contents.json"] = (json.dumps(contenu, indent=2) + "\n").encode()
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
        orphelins = [str(c.relative_to(RACINE))
                     for dossier in (ANDROID, ANDROID_SOMBRE)
                     for c in dossier.glob(f"{PREFIXE_FICHE}*.png") if c not in fichiers]
        orphelins += [str(c.relative_to(RACINE)) for c in ANDROID_SOMBRE.glob("*.png")
                      if c not in fichiers]
        orphelins += [str(c.relative_to(RACINE)) for c in IOS_RESSOURCES.glob("*.xcassets/*.imageset/*-sombre.png")
                      if c not in fichiers and c.name != "icone-sombre.png"]
        orphelins += [str(c.relative_to(RACINE)) for c in IOS_FICHES.glob("*.imageset")
                      if c / "icone.png" not in fichiers]
        if perimes or orphelins:
            print("Variantes de fiches à régénérer :", *perimes, *orphelins, sep="\n  ")
            print("Lancer : python outils/pictogrammes_fiches.py")
            return 1
        print(f"{len(fichiers)} fichiers de variantes à jour.")
        return 0
    for chemin, contenu in fichiers.items():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if not chemin.exists() or chemin.read_bytes() != contenu:
            chemin.write_bytes(contenu)
    print(f"{len(fichiers)} fichiers de variantes écrits.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
