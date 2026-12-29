# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Rauschunterdrückung mit RNNoise (neuronales Netz, läuft komplett auf dem PC)."""
import ctypes
import importlib.util
import sys
from pathlib import Path

import numpy as np

SIZE = 480                    # 10 ms bei 48 kHz


def native_file(package, pattern):
    """Sucht eine Bibliothek eines Pakets, ohne das ganze Paket zu laden."""
    places = [Path(__file__).resolve().parent / "native"]
    spec = importlib.util.find_spec(package)
    if spec and spec.submodule_search_locations:
        places += [Path(p) for p in spec.submodule_search_locations]
    for place in places:
        for f in sorted(place.glob(pattern)):
            return f
    return None


class Denoiser:
    _lib = None

    def __init__(self):
        if Denoiser._lib is None:
            path = native_file("pyrnnoise", "rnnoise.dll" if sys.platform == "win32" else "librnnoise.so")
            if not path:
                raise OSError("RNNoise fehlt")
            lib = ctypes.CDLL(str(path))
            fp = ctypes.POINTER(ctypes.c_float)
            lib.rnnoise_create.argtypes, lib.rnnoise_create.restype = [ctypes.c_void_p], ctypes.c_void_p
            lib.rnnoise_destroy.argtypes, lib.rnnoise_destroy.restype = [ctypes.c_void_p], None
            lib.rnnoise_process_frame.argtypes = [ctypes.c_void_p, fp, fp]
            lib.rnnoise_process_frame.restype = ctypes.c_float
            Denoiser._lib = lib
        self._state = self._lib.rnnoise_create(None)

    def process(self, frame):
        """Liefert (gereinigter Ton, Wahrscheinlichkeit für Sprache). Länge: Vielfaches von 480."""
        data = np.ascontiguousarray(frame, dtype=np.float32).copy()
        fp = ctypes.POINTER(ctypes.c_float)
        prob = 0.0
        for i in range(0, len(data), SIZE):
            ptr = data[i:i + SIZE].ctypes.data_as(fp)
            prob = max(prob, self._lib.rnnoise_process_frame(self._state, ptr, ptr))
        return np.clip(data, -32768, 32767).astype(np.int16), prob

    def __del__(self):
        if getattr(self, "_state", None):
            self._lib.rnnoise_destroy(self._state)
