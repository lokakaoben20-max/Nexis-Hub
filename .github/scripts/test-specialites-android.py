"""Exerce les contrôles accessibles du catalogue sur l'émulateur de démonstration."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def adb(*args):
    return subprocess.check_output(["adb", *args])


def nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/specialites-test.xml")
    return list(ET.fromstring(adb("shell", "cat", "/sdcard/specialites-test.xml")).iter("node"))


def find(label):
    for _ in range(5):
        for node in nodes():
            if label in (node.get("text"), node.get("content-desc")):
                return node
        time.sleep(0.3)
    raise AssertionError(f"Contrôle introuvable : {label}")


def tap(label):
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", find(label).get("bounds")))
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


def catalog(service, dark=False, record=False):
    adb("shell", "cmd", "uimode", "night", "yes" if dark else "no")
    adb("shell", "am", "force-stop", "com.nexishub.app")
    adb("shell", "am", "start", "-W", "-n", "com.nexishub.app/.MainActivity",
        "--es", "capture", "services", "--es", "language", "fr")
    if record:
        # Le runner CI désactive les animations. Enregistrer la transition avec le réglage normal.
        find(service)
        recording = subprocess.Popen(["adb", "shell", "screenrecord", "--time-limit", "8",
                                      "/sdcard/specialites-info.mp4"])
        tap(service)
        if recording.wait(timeout=20) != 0:
            raise RuntimeError("Échec de l’enregistrement de la transition Info")
        adb("pull", "/sdcard/specialites-info.mp4", "captures/android-specialites-info.mp4")
    else:
        tap(service)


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
catalog("Plomberie", dark=True)
tap("Voir ce qui est inclus dans Recherche et réparation de fuites")
find(choose)
capture("android-fuites-sombre")
catalog("Informatique")
tap("Dépannage logiciel d’ordinateurs")
find("Où se fait la prestation ?")
