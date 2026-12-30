# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Prüft die Aufnahme ohne gelben Rand: umschalten, Bild kommt an, zurückschalten."""
import ctypes
import sys
import time

sys.path.insert(0, sys.argv[1])
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
from spdly import capture, win  # noqa: E402

cfg = {"source_mode": "monitor", "monitor": "", "fps": 60, "only_games": False, "game_map": {}, "hide_border": False}
messages = []
m = capture.CaptureManager(cfg, lambda *a: messages.append(a), lambda p: None)
count = [0]
sink = m._sink


def counted(source, img):
    count[0] += 1
    sink(source, img)


m._sink = counted


def run(hide, name):
    cfg["hide_border"] = hide
    time.sleep(3)
    count[0] = 0
    for i in range(60):                                    # Bewegung auf dem Bildschirm erzeugen
        ctypes.windll.user32.InvalidateRect(None, None, True)
        ctypes.windll.user32.SetCursorPos(200 + i * 5, 200)
        time.sleep(0.05)
    light = int(m.latest[:720].max())
    print(name, type(m.source).__name__, "Bilder:", count[0], "Helligkeit bis:", light)
    assert m.source and not m.source.finished and light > 30, messages


print("Bildschirme:", win.list_monitors(), "Rand unter diesem Windows:", win.shows_border())
m.start(1280, 720)
run(False, "normal   ")
run(True, "ohne Rand")
ohne = type(m.source).__name__
run(False, "zurück   ")
assert type(m.source).__name__ != ohne or m.use_gdi
run(True, "ohne Rand")
m.stop()
print("Meldungen:", messages)
print("Aufnahme ohne Rand:", ohne)
