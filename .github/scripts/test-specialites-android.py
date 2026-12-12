"""Exerce les contrôles accessibles du catalogue sur l'émulateur de démonstration."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def adb(*args):
    return subprocess.check_output(["adb", *args])


def nodes():
    # Le catalogue s'ouvre maintenant dans une feuille qui monte : pendant son
    # animation, uiautomator peut ne trouver aucune fenêtre (« null root
    # node ») et n'écrit pas de fichier. On relit alors un peu plus tard.
    for essai in range(10):
        adb("shell", "rm", "-f", "/sdcard/specialites-test.xml")
        subprocess.run(["adb", "shell", "uiautomator", "dump", "/sdcard/specialites-test.xml"], check=False)
        dump = subprocess.run(["adb", "shell", "cat", "/sdcard/specialites-test.xml"], capture_output=True)
        if dump.returncode == 0 and dump.stdout.strip():
            return list(ET.fromstring(dump.stdout).iter("node"))
        time.sleep(0.5)
    raise RuntimeError("uiautomator n'a rendu aucun écran après 10 essais")


def matching(tree, label):
    return next((n for n in tree if label in (n.get("text"), n.get("content-desc"))), None)


def bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node.get("bounds", ""))))


def fail(label, tree):
    visible = sorted({value for n in tree for key in ("text", "content-desc")
                      if (value := n.get(key))})
    capture("android-specialites-echec")
    raise AssertionError(f"Contrôle introuvable : {label}. Contrôles visibles : {visible}")


class SystemDialog(Exception):
    """Un dialogue système a été fermé : l'écran de l'app n'est plus sûr."""


def dismiss_system_dialog(tree):
    """Un émulateur qui démarre peut afficher « … isn't responding » (ANR d'une
    app système, par exemple le lanceur). Ce n'est pas l'app testée : on le
    ferme avec la touche Retour, qui ne peut pas toucher un contrôle de l'app
    (un appui sur « Wait » tombait parfois sur l'app si le dialogue venait de
    disparaître), puis on relance l'app depuis le début."""
    if any("isn't responding" in (n.get("text") or "") for n in tree):
        adb("shell", "input", "keyevent", "BACK")
        time.sleep(1)
        raise SystemDialog()


def find(label):
    for _ in range(8):
        tree = nodes()
        node = matching(tree, label)
        if node is not None:
            return node
        dismiss_system_dialog(tree)
        time.sleep(0.3)
    fail(label, tree)


def find_in_catalog(label):
    # La grille Compose n'expose que les tuiles visibles au test d'accessibilité.
    find("Plomberie")
    for _ in range(8):
        tree = nodes()
        node = matching(tree, label)
        if node is not None:
            return node
        grids = [n for n in tree if n.get("scrollable") == "true" and len(bounds(n)) == 4]
        if not grids:
            break
        x1, y1, x2, y2 = max(map(bounds, grids), key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
        x = (x1 + x2) // 2
        height = y2 - y1
        adb("shell", "input", "swipe", str(x), str(y1 + height * 4 // 5),
            str(x), str(y1 + height // 3), "450")
    fail(label, tree)


def tap_node(node):
    x1, y1, x2, y2 = bounds(node)
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


def tap(label):
    tap_node(find(label))


def catalog(service, dark=False, record=False):
    adb("shell", "cmd", "uimode", "night", "yes" if dark else "no")
    for essai in range(3):
        adb("shell", "am", "force-stop", "com.nexishub.app")
        adb("shell", "am", "start", "-W", "-n", "com.nexishub.app/.MainActivity",
            "--es", "capture", "services", "--es", "language", "fr")
        try:
            tile = find_in_catalog(service)
            break
        except SystemDialog:
            if essai == 2:
                raise
    if record:
        # Le runner CI désactive les animations. Enregistrer la transition avec le réglage normal.
        recording = subprocess.Popen(["adb", "shell", "screenrecord", "--time-limit", "8",
                                      "/sdcard/specialites-info.mp4"])
        tap_node(tile)
        if recording.wait(timeout=20) != 0:
            raise RuntimeError("Échec de l’enregistrement de la transition Info")
        adb("pull", "/sdcard/specialites-info.mp4", "captures/android-specialites-info.mp4")
    else:
        tap_node(tile)


def capture(name):
    Path(f"captures/{name}.png").write_bytes(adb("exec-out", "screencap", "-p"))


choose = "Choisir cette prestation"
info = "Voir ce qui est inclus dans Entretien et nettoyage"
motion = adb("shell", "settings", "get", "global", "animator_duration_scale").decode().strip()
try:
    adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
    catalog("Climatisation", record=True)
finally:
    if motion == "null":
        adb("shell", "settings", "delete", "global", "animator_duration_scale")
    else:
        adb("shell", "settings", "put", "global", "animator_duration_scale", motion)
find(info)
assert sum(n.get("content-desc", "").startswith("Voir ce qui est inclus dans ") for n in nodes()) == 4
tap(info)
find(choose)
capture("android-climatisation-entretien")
adb("shell", "input", "keyevent", "BACK")
find(info)
assert find("Entretien et nettoyage").get("selected") == "false"
tap(info)
tap(choose)
find("Quel type de bâtiment ?")
capture("android-climatisation-batiment")
adb("shell", "cmd", "uimode", "night", "yes")
adb("shell", "am", "force-stop", "com.nexishub.app")
adb("shell", "am", "start", "-W", "-n", "com.nexishub.app/.MainActivity",
    "--es", "capture", "services", "--es", "language", "fr")
find("Plomberie")
capture("android-services-sombre")
catalog("Climatisation", dark=True)
find(info)
capture("android-climatisation-liste-sombre")
tap(info)
find(choose)
capture("android-climatisation-entretien-sombre")
catalog("Plomberie", dark=True)
tap("Voir ce qui est inclus dans Recherche et réparation de fuites")
find(choose)
capture("android-fuites-sombre")
catalog("Informatique")
tap("Dépannage logiciel d’ordinateurs")
find("Où se fait la prestation ?")
