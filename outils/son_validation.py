"""Son de validation du numéro (parcours d'entrée, choix de Ben du 2026-12-28).

Un « toc » boisé, puis 0,32 s plus tard un accord de cloche do, mi, sol avec
une légère harmonique. Calé sur l'animation du N : le toc quand la coche
touche le bas, l'accord quand elle arrive en haut. Même son que la maquette
« NexisHub, parcours d'entrée ».

    python outils/son_validation.py

Sortie : son_validation.wav (mono, 16 bits, 44,1 kHz) pour l'app iOS et
l'app Android.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
SORTIES = (
    RACINE / "app_ios" / "NexisHub" / "Resources" / "son_validation.wav",
    RACINE / "app_android" / "app" / "src" / "main" / "res" / "raw" / "son_validation.wav",
)
TAUX = 44_100
ACCORD = 0.32  # secondes entre le toc et l'accord
DUREE = 1.3


def _note(t: np.ndarray, debut: float, freq: float, duree: float, pic: float, triangle=False, chute=1.0):
    """Une note qui monte en 6 ms puis s'éteint en duree secondes."""
    x = t - debut
    on = x >= 0
    xs = np.where(on, x, 0)
    # Fréquence qui glisse de freq à freq * chute en 80 ms (pour le toc).
    if chute != 1.0:
        k = np.minimum(xs / 0.08, 1.0)
        f = freq * (chute ** k)
        phase = 2 * np.pi * np.cumsum(f) / TAUX
    else:
        phase = 2 * np.pi * freq * xs
    onde = (2 / np.pi) * np.arcsin(np.sin(phase)) if triangle else np.sin(phase)
    attaque = np.minimum(xs / 0.006, 1.0)
    declin = np.exp(np.log(0.0008 / 1.0) * np.clip((xs - 0.006) / duree, 0, 1))
    return np.where(on & (xs <= duree + 0.006), onde * attaque * declin * pic, 0.0)


def fabriquer() -> np.ndarray:
    t = np.arange(int(TAUX * DUREE)) / TAUX
    son = _note(t, 0.0, 330.0, 0.12, 0.30, triangle=True, chute=0.7)
    for i, (f, p) in enumerate(((523.25, 0.16), (659.25, 0.12), (783.99, 0.12), (1567.98, 0.03))):
        son += _note(t, ACCORD + i * 0.018, f, 0.9, p)
    son *= 0.9 / max(1e-9, float(np.max(np.abs(son))))
    return (son * 32767 * 0.8).astype(np.int16)


def main() -> None:
    donnees = fabriquer().tobytes()
    for sortie in SORTIES:
        with wave.open(str(sortie), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(TAUX)
            w.writeframes(donnees)
        print(sortie.relative_to(RACINE))


if __name__ == "__main__":
    main()
