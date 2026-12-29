# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Gemeinsame Zeitachse für Bild und Ton sowie der Ton-Ringpuffer."""
import threading
import time
from collections import deque

import numpy as np

RATE = 48000


class Clock:
    """Sekunden seit Aufnahmestart. Pausen zählen nicht mit."""

    def __init__(self):
        self._lock = threading.Lock()
        self._start = time.perf_counter()
        self._pause_at = None

    @property
    def paused(self):
        return self._pause_at is not None

    def now(self):
        with self._lock:
            t = self._pause_at if self._pause_at is not None else time.perf_counter()
            return t - self._start

    def pause(self):
        with self._lock:
            if self._pause_at is None:
                self._pause_at = time.perf_counter()

    def resume(self):
        with self._lock:
            if self._pause_at is not None:
                self._start += time.perf_counter() - self._pause_at
                self._pause_at = None

    def at(self, t):
        """perf_counter-Zeitpunkt in Aufnahmezeit, None während einer Pause."""
        with self._lock:
            if self._pause_at is not None or t < self._start:
                return None
            return t - self._start


class AudioRing:
    """Ringpuffer, der über absolute Sample-Positionen beschrieben wird."""

    def __init__(self, channels, seconds):
        self.cap = int(seconds * RATE)
        self.buf = np.zeros((self.cap, channels), np.int16)
        self.end = 0
        self._lock = threading.Lock()

    def _spans(self, pos, n):
        a = pos % self.cap
        first = min(n, self.cap - a)
        return (a, 0, first), (0, first, n - first)

    def write(self, pos, data):
        if pos < 0:
            data, pos = data[-pos:], 0
        if len(data) == 0:
            return
        if len(data) > self.cap:
            pos += len(data) - self.cap
            data = data[-self.cap:]
        with self._lock:
            if pos > self.end:                       # Lücke mit Stille füllen
                gap = min(pos - self.end, self.cap)
                for a, _, n in self._spans(pos - gap, gap):
                    self.buf[a:a + n] = 0
            for a, off, n in self._spans(pos, len(data)):
                self.buf[a:a + n] = data[off:off + n]
            self.end = max(self.end, pos + len(data))

    def resize(self, seconds):
        """Passt den Speicher an die Cliplänge an, ohne vorhandenen Ton zu verlieren."""
        cap = int(seconds * RATE)
        if cap == self.cap:
            return
        with self._lock:
            n = min(cap, self.cap, self.end)
            new = np.zeros((cap, self.buf.shape[1]), np.int16)
            pos = self.end - n
            old_idx = 0
            while old_idx < n:                       # stückweise umkopieren
                a, b = (pos + old_idx) % self.cap, (pos + old_idx) % cap
                k = min(n - old_idx, self.cap - a, cap - b)
                new[b:b + k] = self.buf[a:a + k]
                old_idx += k
            self.buf, self.cap = new, cap

    def read(self, pos, n):
        out = np.zeros((n, self.buf.shape[1]), np.int16)
        with self._lock:
            lo = max(pos, self.end - self.cap, 0)
            hi = min(pos + n, self.end)
            if hi > lo:
                for a, off, k in self._spans(lo, hi - lo):
                    out[lo - pos + off:lo - pos + off + k] = self.buf[a:a + k]
        return out


class Aligner:
    """Ordnet ankommende Tonblöcke lückenlos der Zeitachse zu.

    Einzelne Verspätungen werden ignoriert. Erst wenn der Ton eine Sekunde lang
    dauerhaft versetzt ist (Geräte-Drift), wird korrigiert.
    """

    def __init__(self):
        self.next = None
        self.recent = deque()

    def place(self, t_end, n):
        expected = int(t_end * RATE) - n
        if self.next is None or abs(expected - self.next) > RATE * 0.4:
            self.next = expected
            self.recent.clear()
        self.recent.append((t_end, expected - self.next))
        if self.recent[-1][0] - self.recent[0][0] >= 1.0:
            shift = min(d for _, d in self.recent)
            if abs(shift) > RATE * 0.02:
                self.next += shift
                self.recent.clear()
            else:
                while self.recent and t_end - self.recent[0][0] >= 1.0:
                    self.recent.popleft()
        pos = self.next
        self.next += n
        return pos
