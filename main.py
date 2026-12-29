# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Startdatei von SpdlyClips."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # das mitgelieferte Python macht das nicht selbst


def self_test():
    """Prüft bei der Installation, ob Windows alles laden darf. Ohne Fenster, Ergebnis über die Ausgabe."""
    import importlib
    try:
        for name in ("numpy", "cv2", "PySide6.QtWidgets", "PySide6.QtNetwork"):
            importlib.import_module(name)
        from spdly import recorder, ui  # noqa: F401
        if not recorder.probe_encoder(recorder.find_ffmpeg(), "libx264"):
            print("FFmpeg lässt sich nicht starten.")
            return 3
    except Exception:
        traceback.print_exc()
        return 1
    # Fehlt davon etwas, läuft SpdlyClips mit Einschränkungen weiter
    from spdly import apps, denoise
    for label, load in (("schnelle Bildschirmaufnahme", lambda: importlib.import_module("windows_capture")),
                        ("Tonaufnahme", lambda: importlib.import_module("pyaudiowpatch")),
                        ("Tonumwandlung", lambda: importlib.import_module("soxr")),
                        ("eigene Tonspuren pro Programm", apps.load_native),
                        ("Rauschunterdrückung", denoise.Denoiser)):
        try:
            load()
        except Exception as e:
            print(f"BLOCKIERT: {label}")
            print(f"  {e}")
    return 0


def main():
    # Ohne Konsole (pythonw) gibt es keine Ausgabe-Kanäle
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    if "--selbsttest" in sys.argv:
        return self_test()
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SpeedDenis.SpdlyClips")
            ctypes.windll.winmm.timeBeginPeriod(1)
        if "--einrichten" in sys.argv:            # Verknüpfungen und Eintrag unter „Installierte Apps“
            from spdly import einrichten
            einrichten.register()
            return 0
        from spdly.config import Config
        from spdly.ui import run
        return run(Config())
    except Exception:
        text = traceback.format_exc()
        try:
            from spdly.config import data_dir
            data_dir().mkdir(parents=True, exist_ok=True)
            (data_dir() / "fehler.txt").write_text(text, "utf-8")
        except Exception:
            pass
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, "SpdlyClips konnte nicht starten.\n\n" + text[-900:], "SpdlyClips", 0x10)
        return 1


if __name__ == "__main__":
    sys.exit(main())
