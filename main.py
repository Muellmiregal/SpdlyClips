# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Startdatei von SpdlyClips."""
import os
import sys
import traceback


def main():
    # Ohne Konsole (pythonw / .exe) gibt es keine Ausgabe-Kanäle
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    try:
        if sys.platform == "win32":
            import ctypes
            if not getattr(sys, "frozen", False):
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SpeedDenis.SpdlyClips")
            ctypes.windll.winmm.timeBeginPeriod(1)
        if "--selbsttest" in sys.argv:            # prüft nach der Installation, ob Windows alles laden darf
            import cv2, mss, numpy, pyaudiowpatch, soxr, windows_capture  # noqa: F401,E401
            from spdly import apps, denoise, recorder, ui  # noqa: F401
            apps.load_native()
            denoise.Denoiser()
            return 0 if recorder.probe_encoder(recorder.find_ffmpeg(), "libx264") else 3
        if "--einrichten" in sys.argv:            # Verknüpfungen für die Variante mit Python
            from spdly import setup_python
            setup_python.register()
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
