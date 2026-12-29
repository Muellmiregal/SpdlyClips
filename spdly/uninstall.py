# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Deinstallation: entfernt nur Dateien von SpdlyClips. Clips bleiben immer erhalten."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .config import cache_dir, data_dir

PROJECT = ("main.py", "installieren.py", "SpdlyClips.spec", "Setup.iss", "requirements.txt", "version_info.txt", "LIESMICH.txt", "LIZENZEN_UND_HINWEISE.txt", "Installieren.bat",
           "spdly", "licenses", "neu", "__pycache__", ".venv", "build", "dist")
PACKED = ("SpdlyClips.exe", "_internal")
VIDEO = (".mp4", ".wav")
OWN = {"gespeichert.wav"}


def _has_clips(path, clip_dir):
    """True, wenn in `path` Clips liegen könnten. Im Zweifel wird nichts gelöscht."""
    try:
        clips = Path(clip_dir).resolve() if clip_dir else None
        real = path.resolve()
        if clips and (clips == real or real in clips.parents):
            return True
        if path.name == ".venv":                     # enthält Beispieldateien der Pakete, nie Clips
            return False
        for _, _, files in os.walk(path, onerror=_raise):
            if any(f.lower().endswith(VIDEO) and f not in OWN for f in files):
                return True
        return False
    except OSError:
        return True


def _raise(error):
    raise error


def plan(clip_dir, frozen=None, program=None):
    """Liefert (zu löschende Pfade, Ordner die danach nur gelöscht werden, wenn sie leer sind)."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    program = Path(program) if program else \
        Path(sys.executable).resolve().parent if frozen else Path(__file__).resolve().parent.parent
    items, empty = [], []
    if frozen:
        items += [program / n for n in PACKED]
        empty.append(program)
        source = program.parent.parent
        if program.parent.name == "dist" and (source / "spdly" / "uninstall.py").is_file():
            items += [source / n for n in PROJECT]
            empty += [program.parent, source]
    else:
        items += [program / n for n in PROJECT]
        empty.append(program)
    items = [p for p in items if p.exists() and not (p.is_dir() and _has_clips(p, clip_dir))]
    # In den Einstellungs- und Pufferordnern nur bekannte Namen
    items += [p for p in (data_dir() / "einstellungen.json", data_dir() / "einstellungen.tmp",
                          data_dir() / "fehler.txt", cache_dir() / "spdly.lock", cache_dir() / "Puffer",
                          cache_dir() / "Vorschau", cache_dir() / "Bau", cache_dir() / "Update", cache_dir() / "Schnitt")]
    old_data, old_cache = data_dir().with_name("Spdly"), cache_dir().with_name("Spdly")      # Version 1.x
    items += [old_data / "einstellungen.json", old_data / "fehler.txt", old_cache / "spdly.lock", old_cache / "Puffer"]
    empty += [data_dir(), cache_dir(), old_data, old_cache]
    return items, empty


def script(items, empty, pid):
    """Hilfsskript (reines ASCII) und Umgebung mit den Pfaden, damit Umlaute und Sonderzeichen sicher sind."""
    env = {f"SPDLY_D{i}": str(p) for i, p in enumerate(items)}
    env.update({f"SPDLY_E{i}": str(p) for i, p in enumerate(empty)})
    lines = ["@echo off", "rem SpdlyClips - Deinstallation", "setlocal DisableDelayedExpansion",
             "set /a n=0", ":warten", "set /a n+=1",
             f'tasklist /fi "PID eq {pid}" /nh 2>nul | find "{pid}" >nul',
             "if errorlevel 1 goto weiter", "if %n% geq 120 exit /b 1",
             "ping -n 2 127.0.0.1 >nul", "goto warten", ":weiter", "ping -n 3 127.0.0.1 >nul", "set /a n=0",
             ":loeschen", "set /a n+=1", "set rest="]
    for i, p in enumerate(items):
        lines.append(f'rd /s /q "%SPDLY_D{i}%" 2>nul' if p.is_dir() else f'del /f /q "%SPDLY_D{i}%" 2>nul')
        lines.append(f'if exist "%SPDLY_D{i}%" set rest=1')
    lines += ["if not defined rest goto leer", "if %n% geq 15 goto leer", "ping -n 2 127.0.0.1 >nul",
              "goto loeschen", ":leer"]
    # ohne /s: löscht nur leere Ordner
    lines += [f'rd "%SPDLY_E{i}%" 2>nul' for i in range(len(empty))]
    lines += ['del /f /q "%~f0" & exit /b 0']
    return "\r\n".join(lines) + "\r\n", env


def remove_entries():
    """Entfernt Verknüpfungen, Autostart und den Eintrag unter „Installierte Apps“."""
    from . import win
    win.set_autostart(False)
    for link in win.shortcut_paths():
        link.unlink(missing_ok=True)
    win.set_app_entry(None)


def uninstaller():
    """Deinstallationsprogramm des Setups, falls SpdlyClips damit installiert wurde."""
    if not getattr(sys, "frozen", False):
        return None
    found = sorted(Path(sys.executable).resolve().parent.glob("unins*.exe"))
    return found[-1] if found else None


def launch(clip_dir):
    setup = uninstaller()
    if setup:
        subprocess.Popen(f'"{setup}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART', cwd=tempfile.gettempdir(),
                         creationflags=0x08000000)
        return
    text, env = script(*plan(clip_dir), os.getpid())
    fd, name = tempfile.mkstemp(prefix="spdly_entfernen_", suffix=".bat")
    with os.fdopen(fd, "wb") as f:
        f.write(text.encode("ascii"))
    subprocess.Popen(["cmd.exe", "/d", "/c", name], cwd=tempfile.gettempdir(), creationflags=0x08000000,
                     env={**os.environ, **env}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
