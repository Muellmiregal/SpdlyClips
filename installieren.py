# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Installiert die Variante mit Python für den angemeldeten Benutzer. Es entsteht keine eigene EXE.

Läuft mit dem normalen Python und braucht selbst keine Zusatzpakete. Das laufende SpdlyClips wird erst
beendet, wenn die neue Version fertig vorbereitet und geprüft ist.
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
LOCAL = Path(os.environ["LOCALAPPDATA"])
TARGET = LOCAL / "Programs" / "SpdlyClips"
CACHE = LOCAL / "SpdlyClips"
STATUS = CACHE / "Update" / "status.txt"
NEW = TARGET / "neu"
OLD_FILES = ("SpdlyClips.exe", "_internal", "main.py", "spdly", "licenses", "requirements.txt", "SpdlyClips.spec",
             "version_info.txt", "Installieren.bat", "installieren.py", "unins000.exe", "unins000.dat", "unins000.msg")
HIDDEN = 0x08000000


def step(text):
    print(f">>> {text}", flush=True)
    try:
        STATUS.parent.mkdir(parents=True, exist_ok=True)
        STATUS.write_text(text, "utf-8")
    except OSError:
        pass


def run(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       creationflags=HIDDEN, **kw)
    text = r.stdout.decode("utf-8", "replace").strip()
    if text:
        print(text, flush=True)
    if r.returncode:
        raise RuntimeError(f"Schritt fehlgeschlagen ({r.returncode}): {text[-600:]}")


def remove(path):
    for attempt in range(20):
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
            return
        except OSError:
            if attempt == 19:
                raise
            time.sleep(1)


def move(old, new):
    """Virenscanner halten neue Dateien manchmal kurz fest, daher mehrere Versuche."""
    for attempt in range(30):
        try:
            os.replace(old, new)
            return
        except OSError:
            if attempt == 29:
                raise
            time.sleep(1)


def python_of(venv, name="python.exe"):
    return venv / "Scripts" / name


def prepare():
    """Legt die neue Version neben die alte. Liefert die vorbereitete Python-Umgebung oder None, wenn die alte passt."""
    remove(NEW)
    NEW.mkdir(parents=True)
    ignore = shutil.ignore_patterns("__pycache__")
    shutil.copytree(SOURCE / "spdly", NEW / "spdly", ignore=ignore, copy_function=shutil.copyfile)
    shutil.copytree(SOURCE / "licenses", NEW / "licenses", copy_function=shutil.copyfile)
    for name in ("main.py", "requirements.txt"):
        shutil.copyfile(SOURCE / name, NEW / name)
    current, wanted = TARGET / ".venv", f"{sys.version}\n" + (SOURCE / "requirements.txt").read_text("utf-8")
    try:
        same = (current / "bausteine.txt").read_text("utf-8") == wanted
        if same:
            step("Neue Version wird geprüft")
            run(python_of(current), NEW / "main.py", "--selbsttest")
            return None
    except (OSError, RuntimeError):
        pass
    step("Bausteine werden geladen (kann ein paar Minuten dauern)")
    venv = NEW / ".venv"
    run(sys.executable, "-m", "venv", venv)
    pip = [python_of(venv), "-m", "pip", "install", "-q", "--disable-pip-version-check"]
    run(*pip, "-r", SOURCE / "requirements.txt")
    run(*pip, "--no-deps", "--only-binary=:all:", "pyrnnoise", "proc-tap")
    step("Neue Version wird geprüft")
    run(python_of(venv), NEW / "main.py", "--selbsttest")
    (venv / "bausteine.txt").write_text(wanted, "utf-8")
    return venv


def quit_running():
    exe, pyw = TARGET / "SpdlyClips.exe", python_of(TARGET / ".venv", "pythonw.exe")
    cmd = [exe] if exe.exists() else [pyw, TARGET / "main.py"] if pyw.exists() else None
    if cmd:
        try:
            subprocess.run([*map(str, cmd), "--beenden"], timeout=60, creationflags=HIDDEN, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            pass                                           # z. B. EXE in Quarantäne
    lock = CACHE / "spdly.lock"
    for _ in range(120):
        try:
            lock.unlink(missing_ok=True)
            break
        except OSError:
            time.sleep(1)
    else:
        raise RuntimeError("SpdlyClips läuft noch. Beende es im Infobereich und versuche es erneut.")
    time.sleep(2)


def main():
    step("SpdlyClips wird vorbereitet")
    venv = prepare()
    step("SpdlyClips wird installiert und startet gleich neu")
    quit_running()
    for name in OLD_FILES:
        remove(TARGET / name)
    if venv:
        remove(TARGET / ".venv")
    for item in list(NEW.iterdir()):
        move(item, TARGET / item.name)
    remove(NEW)
    run(python_of(TARGET / ".venv"), TARGET / "main.py", "--einrichten")
    step("Fertig! SpdlyClips startet jetzt. Du findest es im Startmenü und auf dem Desktop.")
    if "--ohne-start" not in sys.argv:
        subprocess.Popen([str(python_of(TARGET / ".venv", "pythonw.exe")), str(TARGET / "main.py")], cwd=TARGET,
                         creationflags=HIDDEN, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        step(f"FEHLER: {e}")
        shutil.rmtree(NEW, ignore_errors=True)
        sys.exit(1)
