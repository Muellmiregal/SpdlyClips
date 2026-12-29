# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Baut SpdlyClips und installiert es für den angemeldeten Benutzer. Wird von Installieren.bat gestartet."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
from spdly import APP_NAME, AUTHOR, VERSION, win  # noqa: E402
from spdly.config import Config, cache_dir  # noqa: E402
from spdly.uninstall import PACKED, PROJECT  # noqa: E402

TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / APP_NAME
BUILD = cache_dir() / "Bau"
HIDDEN = 0x08000000


def step(text):
    print(f"\n>>> {text}", flush=True)


def wait_for_old_version():
    """Version 1.x muss von Hand beendet werden."""
    lock = cache_dir().with_name("Spdly") / "spdly.lock"
    while lock.exists():
        try:
            lock.unlink()
        except OSError:
            input("Das alte Spdly läuft noch. Beende es im Infobereich (Rechtsklick auf das Logo, Beenden)\n"
                  "und drücke dann Enter: ")


def quit_running():
    from PySide6.QtCore import QCoreApplication
    from spdly.ui import send
    app = QCoreApplication([])                             # noqa: F841 - muss für die Verbindung leben
    if send("beenden"):
        step("Laufendes SpdlyClips wird beendet")
        lock = cache_dir() / "spdly.lock"
        for _ in range(90):
            time.sleep(1)
            try:
                lock.unlink(missing_ok=True)
                break
            except OSError:
                pass
        time.sleep(2)


def build_exe():
    """Liefert den Ordner mit der fertigen EXE oder None, wenn Windows sie nicht starten lässt."""
    step("SpdlyClips.exe wird gebaut (1 bis 3 Minuten)")
    r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "ERROR",
                        "--distpath", str(BUILD / "dist"), "--workpath", str(BUILD / "work"),
                        str(SOURCE / "SpdlyClips.spec")], cwd=SOURCE)
    folder = BUILD / "dist" / APP_NAME
    if r.returncode or not (folder / f"{APP_NAME}.exe").exists():
        print("Die EXE konnte nicht gebaut werden.")
        return None
    step("Die EXE wird geprüft")
    try:
        code = subprocess.run([str(folder / f"{APP_NAME}.exe"), "--selbsttest"], timeout=180).returncode
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"Windows startet die EXE nicht: {e}")
        return None
    if code:
        print("Windows hat Teile der EXE blockiert.")
        return None
    return folder


def clear_target():
    """Entfernt nur Programmdateien der alten Installation."""
    for name in PACKED + PROJECT:
        path = TARGET / name
        for attempt in range(10):
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                elif path.exists():
                    path.unlink()
                break
            except OSError:
                if attempt == 9:
                    raise
                time.sleep(1)


def install_exe(folder):
    step(f"Installation nach {TARGET}")
    clear_target()
    shutil.copytree(folder, TARGET, dirs_exist_ok=True, copy_function=shutil.copyfile)
    exe = TARGET / f"{APP_NAME}.exe"
    return exe, "", exe


def install_python():
    """Gleiches Programm ohne eigene EXE: läuft über das signierte Python."""
    step("SpdlyClips wird ohne eigene EXE installiert")
    clear_target()
    TARGET.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOURCE / "main.py", TARGET / "main.py")
    shutil.copytree(SOURCE / "spdly", TARGET / "spdly", ignore=shutil.ignore_patterns("__pycache__"),
                    copy_function=shutil.copyfile)
    subprocess.run([sys.executable, "-m", "venv", str(TARGET / ".venv")], check=True)
    py = TARGET / ".venv" / "Scripts" / "python.exe"
    subprocess.run([str(py), "-m", "pip", "install", "-q", "-r", str(SOURCE / "requirements.txt")], check=True)
    subprocess.run([str(py), "-m", "pip", "install", "-q", "--no-deps", "--only-binary=:all:", "pyrnnoise",
                    "proc-tap"], check=True)
    subprocess.run([str(py), str(TARGET / "main.py"), "--selbsttest"], check=True)
    return py.with_name("pythonw.exe"), f'"{TARGET / "main.py"}"', TARGET / "spdly" / "assets" / "spdly.ico"


def register(program, arguments, icon):
    step("Startmenü, Desktop und Windows-Apps")
    for link in win.shortcut_paths():
        win.create_shortcut(link, program, arguments, TARGET, icon)
    size = sum(f.stat().st_size for f in TARGET.rglob("*") if f.is_file()) // 1024
    win.set_app_entry({
        "DisplayName": APP_NAME, "DisplayVersion": VERSION, "Publisher": AUTHOR, "DisplayIcon": str(icon),
        "InstallLocation": str(TARGET), "Comments": "KI-generiert", "EstimatedSize": size, "NoModify": 1, "NoRepair": 1,
        "UninstallString": f'"{program}" {arguments} --deinstallieren'.replace("  ", " ")})


def main():
    print(f"{APP_NAME} {VERSION} von {AUTHOR} (KI-generiert)")
    wait_for_old_version()
    Config()                                               # übernimmt Einstellungen aus Version 1.x
    folder = build_exe()
    quit_running()
    try:
        program, arguments, icon = install_exe(folder) if folder else install_python()
    finally:
        shutil.rmtree(BUILD, ignore_errors=True)
    register(program, arguments, icon)
    step("Fertig! SpdlyClips startet jetzt. Du findest es im Startmenü und auf dem Desktop.")
    if "--ohne-start" not in sys.argv:
        subprocess.Popen(f'"{program}" {arguments}', cwd=TARGET, creationflags=HIDDEN | 0x00000008,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
