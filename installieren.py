# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Installiert oder aktualisiert SpdlyClips für den angemeldeten Benutzer.

Läuft mit dem mitgelieferten Python. Das laufende SpdlyClips wird erst beendet, wenn die neue Version
vorbereitet und geprüft ist. Mit --fenster gibt es ein Fenster mit Fortschritt.
"""
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get("LOCALAPPDATA", ""))
TARGET = LOCAL / "Programs" / "SpdlyClips"
CACHE = LOCAL / "SpdlyClips"
STATUS = CACHE / "Update" / "status.txt"
NEW = TARGET / "neu"
CODE = ("main.py", "installieren.py", "LIESMICH.txt", "LIZENZEN_UND_HINWEISE.txt", "laufzeit.txt", "spdly", "licenses")
# Dateien aus älteren Versionen (eigene EXE oder eigene Python-Umgebung)
OLD_FILES = ("SpdlyClips.exe", "_internal", ".venv", "requirements.txt", "SpdlyClips.spec", "version_info.txt",
             "Installieren.bat")
HIDDEN = 0x08000000


class Report:
    """Meldungen für Fenster, Protokoll und Update-Anzeige."""
    on_text = staticmethod(lambda text: None)
    on_progress = staticmethod(lambda value: None)
    blocked = []                                           # Bausteine, die Windows nicht laden lässt


def step(text):
    if sys.stdout:
        print(f">>> {text}", flush=True)
    Report.on_text(text)
    try:
        STATUS.parent.mkdir(parents=True, exist_ok=True)
        STATUS.write_text(text, "utf-8")
    except OSError:
        pass


def run(*cmd, timeout=300):
    r = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       creationflags=HIDDEN, timeout=timeout)
    text = r.stdout.decode("utf-8", "replace").strip()
    if text and sys.stdout:
        print(text, flush=True)
    if r.returncode:
        raise RuntimeError(f"Schritt fehlgeschlagen ({r.returncode}): {text[-600:]}")
    return text


def retry(action):
    """Virenscanner halten neue Dateien manchmal kurz fest, daher mehrere Versuche."""
    for attempt in range(30):
        try:
            return action()
        except OSError:
            if attempt == 29:
                raise
            time.sleep(1)


def remove(path):
    retry(lambda: shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True))


def read(path):
    try:
        return path.read_text("utf-8").strip()
    except OSError:
        return ""


def copy_tree(source, target):
    files = [f for f in source.rglob("*") if f.is_file() and "__pycache__" not in f.parts]
    total, done, shown = sum(f.stat().st_size for f in files) or 1, 0, 0.0
    for f in files:
        to = target / f.relative_to(source)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, to)
        done += f.stat().st_size
        if done / total - shown > 0.005:
            shown = done / total
            Report.on_progress(shown)


def prepare():
    """Legt die neue Version neben die alte und prüft sie. True, wenn auch Python ausgetauscht wird."""
    retry(lambda: shutil.rmtree(NEW, ignore_errors=False) if NEW.exists() else None)
    NEW.mkdir(parents=True)
    for name in CODE:
        if (SOURCE / name).is_dir():
            copy_tree(SOURCE / name, NEW / name)
        else:
            shutil.copyfile(SOURCE / name, NEW / name)
    wanted = read(SOURCE / "laufzeit.txt")
    python, bring = TARGET / "python", False
    if read(python / "laufzeit.txt") != wanted:
        if read(SOURCE / "python" / "laufzeit.txt") != wanted:
            raise RuntimeError("Dieses Update passt nicht zur installierten Version. Lade das ganze Paket.")
        step("Dateien werden kopiert")
        copy_tree(SOURCE / "python", NEW / "python")
        python, bring = NEW / "python", True
    step("Neue Version wird geprüft")
    text = run(python / "python.exe", "-X", "utf8", NEW / "main.py", "--selbsttest")
    Report.blocked = [line[11:] for line in text.splitlines() if line.startswith("BLOCKIERT: ")]
    return bring


def quit_running():
    main = TARGET / "main.py"
    for program in (TARGET / "python" / "pythonw.exe", TARGET / "SpdlyClips.exe", TARGET / ".venv/Scripts/pythonw.exe"):
        if not program.exists():
            continue
        cmd = [str(program)] + ([] if program.name == "SpdlyClips.exe" else [str(main)]) + ["--beenden"]
        try:
            subprocess.run(cmd, timeout=60, creationflags=HIDDEN, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            break
        except (OSError, subprocess.TimeoutExpired):
            pass                                           # z. B. alte EXE in Quarantäne
    for name in ("SpdlyClips", "Spdly"):                   # „Spdly“: Version 1.x
        lock = LOCAL / name / "spdly.lock"
        for _ in range(120):
            try:
                lock.unlink(missing_ok=True)
                break
            except OSError:
                if name == "Spdly":
                    step("Das alte Spdly läuft noch. Beende es bitte im Infobereich.")
                time.sleep(1)
        else:
            raise RuntimeError("SpdlyClips läuft noch. Beende es im Infobereich und versuche es erneut.")
    time.sleep(1)


def install():
    step("SpdlyClips wird vorbereitet")
    TARGET.mkdir(parents=True, exist_ok=True)
    first_time = not (TARGET / "python").exists()
    bring = prepare()
    step("SpdlyClips wird installiert" + ("" if first_time else " und startet gleich neu"))
    quit_running()
    for name in OLD_FILES + (("unins000.exe", "unins000.dat", "unins000.msg") if first_time else ()):
        remove(TARGET / name)
    for name in CODE + (("python",) if bring else ()):
        remove(TARGET / name)
        retry(lambda name=name: os.replace(NEW / name, TARGET / name))
    remove(NEW)
    run(TARGET / "python" / "python.exe", TARGET / "main.py", "--einrichten")
    step("Fertig!")


def start_app():
    subprocess.Popen([str(TARGET / "python" / "pythonw.exe"), str(TARGET / "main.py")], cwd=TARGET, creationflags=HIDDEN,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def guarded():
    """Liefert den Fehlertext oder None."""
    try:
        install()
        return None
    except Exception as e:
        shutil.rmtree(NEW, ignore_errors=True)
        step(f"FEHLER: {e}")
        return str(e)


def window():
    from PySide6.QtCore import QObject, Qt, QTimer, Signal
    from PySide6.QtGui import QIcon, QPixmap
    from PySide6.QtWidgets import QApplication, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

    class Link(QObject):
        text = Signal(str)
        progress = Signal(float)
        done = Signal(object)
    app = QApplication([])
    logo_file = str(SOURCE / "spdly" / "assets" / "spdly-logo-512.png")
    app.setWindowIcon(QIcon(logo_file))
    link, w = Link(), QWidget()
    w.setWindowTitle("SpdlyClips installieren")
    w.setFixedSize(460, 380)
    w.setStyleSheet("QWidget { background: #0D0C08; color: #F4F0E2; font-family: 'Segoe UI'; font-size: 10pt; }"
                    "QLabel#t { color: #F5C22B; font-size: 20pt; font-weight: 700; } QLabel#k { color: #B5AD94; }"
                    "QProgressBar { background: #3A3420; border: none; border-radius: 4px; max-height: 8px; }"
                    "QProgressBar::chunk { background: #F5C22B; border-radius: 4px; }"
                    "QPushButton { background: #F5C22B; color: #14110A; font-weight: 600; border: none;"
                    " border-radius: 6px; padding: 9px 22px; } QPushButton:hover { background: #FFD65A; }")
    col = QVBoxLayout(w)
    col.setContentsMargins(36, 28, 36, 28)
    col.setSpacing(12)
    logo, title, text, bar = QLabel(), QLabel("SpdlyClips"), QLabel(), QProgressBar()
    logo.setPixmap(QPixmap(logo_file).scaled(110, 110, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation))
    title.setObjectName("t")
    text.setWordWrap(True)
    text.setMinimumHeight(56)
    bar.setTextVisible(False)
    bar.setRange(0, 0)
    foot = QLabel("von SpeedDenis · KI-generiert")
    foot.setObjectName("k")
    button = QPushButton("SpdlyClips starten")
    button.hide()
    for item in (logo, title, text):
        item.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(item)
    col.addWidget(bar)
    col.addWidget(button, 0, Qt.AlignmentFlag.AlignCenter)
    col.addStretch(1)
    foot.setAlignment(Qt.AlignmentFlag.AlignCenter)
    col.addWidget(foot)
    state = {"error": None, "busy": True}

    def show_progress(value):
        bar.setRange(0, 1000)
        bar.setValue(int(value * 1000))

    def show_text(value):
        text.setText(value)
        bar.setRange(0, 0)

    def finish(error):
        state.update(error=error, busy=False)
        bar.hide()
        if error:
            text.setText(f"Die Installation hat nicht geklappt.\n{error[:300]}")
            button.setText("Schließen")
        else:
            text.setText("Fertig! Du findest SpdlyClips im Startmenü und auf dem Desktop."
                         + (f"\nWindows blockiert: {', '.join(Report.blocked)}." if Report.blocked else ""))
        button.show()
        button.setFocus()
        if "--auto" in sys.argv:
            QTimer.singleShot(500, click)

    def click():
        if not state["error"]:
            start_app()
        state["closed"] = True
        w.close()

    def close_event(event):
        event.ignore() if state["busy"] else event.accept()
    w.closeEvent = close_event
    button.clicked.connect(click)
    link.text.connect(show_text)
    link.progress.connect(show_progress)
    link.done.connect(finish)
    Report.on_text, Report.on_progress = link.text.emit, link.progress.emit
    w.show()
    threading.Thread(target=lambda: link.done.emit(guarded()), daemon=True).start()
    app.exec()
    return 1 if state["error"] else 0


def main():
    if "--fenster" in sys.argv:
        return window()
    error = guarded()
    if not error and "--ohne-start" not in sys.argv:
        start_app()
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
