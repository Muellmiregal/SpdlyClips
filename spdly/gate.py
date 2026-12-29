# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Sprachaktivierung: lässt das Mikrofon nur beim Sprechen durch."""
from collections import deque

import numpy as np

from .timeline import RATE

FRAME = RATE // 50            # 20 ms
PRE_FRAMES = 10               # 200 ms Vorlauf
FADE = RATE // 100            # 10 ms weiches Ein-/Ausblenden


def level_db(samples):
    if len(samples) == 0:
        return -90.0
    rms = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2)))
    return max(-90.0, 20 * np.log10(rms / 32768 + 1e-9))


class MicGate:
    def __init__(self, cfg):
        self.cfg = cfg
        try:
            import webrtcvad
            self.vad = webrtcvad.Vad(3)
        except Exception:
            self.vad = None
        try:
            from .denoise import Denoiser
            self.clean, self.clean2 = Denoiser(), Denoiser()
        except Exception:
            self.clean = None
        self.voice = None
        self.queue = deque()
        self.index = 0
        self.last_speech = -10 ** 9
        self.gain = 0.0
        self.floor = -60.0
        self.hits = 0
        self.level = -90.0
        self.open = False

    def _is_speech(self, frame, db):
        if not self.cfg["vad_auto"]:
            return db >= self.cfg["vad_threshold"]
        # Grundrauschen: schnell nach unten, langsam nach oben
        self.floor += (db - self.floor) * (0.2 if db < self.floor else 0.004)
        self.floor = min(max(self.floor, -80.0), -30.0)
        loud = db > max(self.floor + 8, -65)
        if self.voice is not None:
            voice = self.voice > (0.35 if self.open else 0.6)
        else:
            voice = self.vad.is_speech(frame.tobytes(), RATE) if self.vad else True
        self.hits = self.hits + 1 if loud and voice else 0
        return self.hits >= 3 or (self.hits > 0 and self.open)

    def process(self, pos, frame):
        """Nimmt 20 ms entgegen, liefert (Position, Block) 200 ms verzögert oder None."""
        mode, noise = self.cfg["mic_mode"], self.cfg["noise"]
        if self.clean and (noise != "Aus" or (mode == "vad" and self.cfg["vad_auto"])):
            cleaned, self.voice = self.clean.process(frame)
            if noise != "Aus":
                frame, delay = cleaned, FRAME               # RNNoise verzögert um 20 ms
                if noise == "Stark":
                    frame, _ = self.clean2.process(frame)
                    delay = 2 * FRAME
                pos = None if pos is None else pos - delay
        else:
            self.voice = None
        self.level = level_db(frame)
        if mode == "always" or (mode == "vad" and self._is_speech(frame, self.level)):
            self.last_speech = self.index
        hang = 0 if mode != "vad" else round(self.cfg["vad_hang_ms"] / 20)
        self.open = mode != "off" and self.index - self.last_speech <= hang
        self.queue.append((self.index, pos, frame))
        self.index += 1
        if len(self.queue) <= PRE_FRAMES:
            return None
        idx, pos, frame = self.queue.popleft()
        target = 1.0 if mode != "off" and self.last_speech >= idx - hang else 0.0
        if target == 0.0 and self.gain == 0.0:
            return pos, np.zeros(FRAME, np.int16)
        env = np.full(FRAME, target, np.float32)
        env[:FADE] = np.linspace(self.gain, target, FADE, dtype=np.float32)
        self.gain = target
        return pos, (frame * env).astype(np.int16)
