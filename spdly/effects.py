# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Effekte beim Schneiden. Vorschau und fertiger Clip benutzen denselben Code."""
from dataclasses import dataclass, field

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen

NAMES = {"tempo": "Tempo", "zoom": "Zoom", "text": "Text", "musik": "Musik"}
RAMP = 0.3                    # Sekunden zum Hinein- und Herauszoomen


@dataclass
class Effect:
    kind: str
    start: float
    end: float
    speed: float = 0.5
    factor: float = 2.0
    x: float = 0.5
    y: float = 0.5
    text: str = "Text"
    place: str = "unten"      # oben | mitte | unten
    size: float = 0.09        # Anteil der Bildhöhe
    color: str = "#FFFFFF"
    volume: int = 60
    name: str = ""
    music: object = None      # Samples (n, 2), int16
    cache: dict = field(default_factory=dict, repr=False, compare=False)

    def active(self, t):
        return self.start <= t < self.end


class TimeMap:
    """Rechnet zwischen Zeit im Original und Zeit im fertigen Clip um (Zeitlupe, Zeitraffer)."""

    def __init__(self, seconds, effects=()):
        tempo = [e for e in effects if e.kind == "tempo"]
        edges = sorted({0.0, seconds, *(min(max(v, 0), seconds) for e in tempo for v in (e.start, e.end))})
        self.src, self.out = [0.0], [0.0]
        for a, b in zip(edges, edges[1:]):
            speed = 1.0
            for e in tempo:
                if e.active((a + b) / 2):
                    speed *= e.speed
            self.src.append(b)
            self.out.append(self.out[-1] + (b - a) / speed)
        self.identity = not tempo

    def to_out(self, t):
        return np.interp(t, self.src, self.out)

    def to_src(self, t):
        return np.interp(t, self.out, self.src)


def zoom_frame(img, effects, t):
    for e in effects:
        if e.kind != "zoom" or not e.active(t):
            continue
        ramp = min(RAMP, (e.end - e.start) / 3)
        k = min(1.0, (t - e.start) / ramp, (e.end - t) / ramp) if ramp > 0 else 1.0
        k = max(0.0, k) ** 2 * (3 - 2 * max(0.0, k))              # weich anfahren
        f = 1 + (e.factor - 1) * k
        h, w = img.shape[:2]
        cw, ch = w / f, h / f
        x = min(max(e.x * w - cw / 2, 0), w - cw)
        y = min(max(e.y * h - ch / 2, 0), h - ch)
        m = np.float32([[f, 0, -x * f], [0, f, -y * f]])
        img = cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return img


def _text_layer(e, w, h):
    """Text als BGRA-Ausschnitt mit Position, einmal pro Größe gezeichnet."""
    key = (e.text, e.place, e.size, e.color, w, h)
    if key in e.cache:
        return e.cache[key]
    font = QFont("Segoe UI")
    font.setWeight(QFont.Weight.Black)
    font.setPixelSize(max(6, round(h * e.size)))
    lines = [ln for ln in e.text.replace("\\n", "\n").split("\n")] or [""]
    widest = max(QFontMetricsF(font).horizontalAdvance(ln) for ln in lines)
    if widest > w * 0.92:
        font.setPixelSize(max(6, int(font.pixelSize() * w * 0.92 / widest)))
    fm = QFontMetricsF(font)
    pad = max(2, round(font.pixelSize() * 0.12))
    th = int(fm.height() * len(lines)) + 2 * pad
    img = QImage(w, th, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    for i, ln in enumerate(lines):
        path.addText((w - fm.horizontalAdvance(ln)) / 2, pad + fm.ascent() + i * fm.height(), font, ln)
    p.strokePath(path, QPen(QColor(0, 0, 0, 230), pad * 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
    p.fillPath(path, QColor(e.color))
    p.end()
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(th, img.bytesPerLine())[:, :w * 4].reshape(th, w, 4).copy()
    margin = round(h * 0.06)
    y = {"oben": margin, "mitte": (h - th) // 2}.get(e.place, h - th - margin)
    y = min(max(0, y), max(0, h - th))
    e.cache.clear()
    e.cache[key] = (arr[:h].astype(np.uint16), y)
    return e.cache[key]


def draw_text(img, effects, t):
    for e in effects:
        if e.kind != "text" or not e.active(t) or not e.text.strip():
            continue
        layer, y = _text_layer(e, img.shape[1], img.shape[0])
        if not img.flags.writeable:
            img = img.copy()
        part = img[y:y + layer.shape[0]]
        part[:] = (layer[..., :3] + part * (255 - layer[..., 3:]) // 255).astype(np.uint8)
    return img


def lane_color(kind):
    return {"tempo": "#6FB7E8", "zoom": "#8FD18A", "text": "#F5C22B", "musik": "#D59BE8"}[kind]


def mix_music(effects, tmap, out_pos, n, rate):
    """Musik läuft im fertigen Clip immer in normalem Tempo."""
    total = np.zeros((n, 2), np.float32)
    for e in effects:
        if e.kind != "musik" or e.music is None:
            continue
        a, b = round(float(tmap.to_out(e.start)) * rate), round(float(tmap.to_out(e.end)) * rate)
        b = min(b, a + len(e.music))
        lo, hi = max(out_pos, a), min(out_pos + n, b)
        if lo >= hi:
            continue
        part = e.music[lo - a:hi - a].astype(np.float32) * (e.volume / 100)
        fade = min(rate // 2, (b - a) // 2)                      # weiches Ende
        idx = np.arange(lo, hi)
        if fade:
            part *= np.clip((b - idx) / fade, 0, 1).astype(np.float32)[:, None]
        total[lo - out_pos:hi - out_pos] += part
    return total


__all__ = ["Effect", "TimeMap", "NAMES", "zoom_frame", "draw_text", "mix_music", "lane_color"]
