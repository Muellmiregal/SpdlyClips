# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Einstellungen: laden, prüfen und dauerhaft speichern."""
import copy
import json
import os
import sys
import threading
from pathlib import Path

DEFAULTS = {
    "clip_seconds": 30,
    "hotkey": {"vk": 0x79, "mods": 0, "name": "F10"},
    "source_mode": "monitor",        # monitor | window
    "marker_key": {"vk": 0x78, "mods": 0, "name": "F9"},
    "update_repo": "Muellmiregal/SpdlyClips",               # GitHub-Projekt „name/projekt“, leer = nur Downloads-Ordner
    "last_version": "",              # zuletzt gestartete Version, für die Meldung nach einem Update
    "monitor": "",                   # Gerätename, leer = Hauptbildschirm
    "only_games": False,
    "hide_border": False,            # Windows 10: ohne gelben Rand aufnehmen
    "resolution": "1920x1080",
    "fps": 60,
    "quality": "Hoch",
    "system_audio": True,
    "system_volume": 100,
    "mic_mode": "vad",               # off | always | vad
    "mic_device": "",                # leer = Windows-Standard
    "mic_volume": 100,
    "vad_auto": True,
    "vad_threshold": -45,
    "vad_hang_ms": 300,
    "noise": "Normal",
    "split_tracks": True,
    "tracks_as_files": True,
    "discord_mb": 20,                # Upload-Limit für „Für Discord“
    "schema": 4,
    "discord_audio": False,          # erst nach ausdrücklicher Auswahl
    "auto_update": False,            # fragt GitHub, daher nur mit Zustimmung
    "notice": 0,                     # zuletzt bestätigter Hinweis
    "autostart": False,              # nur auf Wunsch
    "output_dir": "",
    "game_folders": True,
    "game_map": {},                  # {"spiel.exe": "Ordnername"}, "" = kein Spiel
    "sound": True,
    "notify": True,
}
CHOICES = {
    "source_mode": ("monitor", "window"),
    "resolution": ("1280x720", "1920x1080", "2560x1440", "3840x2160"),
    "fps": (30, 60),
    "discord_mb": (10, 20, 50, 100, 500),
    "quality": ("Niedrig", "Mittel", "Hoch", "Sehr hoch"),
    "noise": ("Aus", "Normal", "Stark"),
    "mic_mode": ("off", "always", "vad"),
}
RANGES = {
    "clip_seconds": (1, 300),
    "system_volume": (0, 200),
    "mic_volume": (0, 300),
    "vad_threshold": (-80, 0),
    "vad_hang_ms": (0, 2000),
}


def data_dir() -> Path:
    base = os.environ.get("APPDATA") if sys.platform == "win32" else None
    return Path(base or Path.home() / ".config") / "SpdlyClips"


def cache_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else None
    return Path(base or Path.home() / ".cache") / "SpdlyClips"


class Config:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "einstellungen.json"
        self._lock = threading.Lock()
        self._d = copy.deepcopy(DEFAULTS)
        if path is None and not self.path.exists():
            old = data_dir().with_name("Spdly") / "einstellungen.json"      # aus Version 1.x übernehmen
            if old.is_file():
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    self.path.write_bytes(old.read_bytes())
                except OSError:
                    pass
        try:
            loaded = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            loaded = {}
        if isinstance(loaded, dict):
            if loaded.get("schema") != DEFAULTS["schema"]:
                if loaded.get("schema") is None:
                    loaded.pop("tracks_as_files", None)  # seit 2.1 standardmäßig an
                loaded.pop("discord_audio", None)        # wird seit 2.1.2 einmal ausdrücklich gefragt
                if not loaded.get("update_repo"):
                    loaded.pop("update_repo", None)      # seit 2.1.1 voreingestellt
                loaded.pop("schema", None)
            for key, value in loaded.items():
                if self._valid(key, value):
                    self._d[key] = value

    @staticmethod
    def _valid(key, value):
        if key not in DEFAULTS or type(value) is not type(DEFAULTS[key]):
            return False
        if key in CHOICES:
            return value in CHOICES[key]
        if key in RANGES:
            return RANGES[key][0] <= value <= RANGES[key][1]
        if key in ("hotkey", "marker_key"):
            return all(isinstance(value.get(k), int) for k in ("vk", "mods")) \
                and isinstance(value.get("name"), str)
        if key == "game_map":
            return all(isinstance(v, str) for v in value.values())
        return True

    def __getitem__(self, key):
        return self._d[key]

    def set(self, key, value):
        if not self._valid(key, value):
            raise ValueError(f"Ungültiger Wert für {key}: {value!r}")
        with self._lock:
            self._d[key] = value
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._d, indent=2, ensure_ascii=False), "utf-8")
            os.replace(tmp, self.path)
