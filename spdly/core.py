# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Verbindet Bild, Ton, Encoder und Spielerkennung."""
import queue
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

from . import games, win
from .audio import AudioEngine
from .capture import CaptureManager
from .config import cache_dir
from .recorder import LABELS, ClipError, Session, find_ffmpeg, probe_encoder


def clip_path(base, game, when, use_folders):
    """Ordner und eindeutiger Dateiname für einen Clip."""
    folder = Path(base) / (game or games.OTHER) if use_folders else Path(base)
    stem = f"{game or 'Clip'}_{when:%Y-%m-%d_%H-%M-%S}"
    path, n = folder / f"{stem}.mp4", 2
    while path.exists() or path.with_name(path.stem + ".part.mp4").exists():
        path, n = folder / f"{stem}_{n}.mp4", n + 1
    return path


class Core:
    def __init__(self, cfg, on_message, on_state, on_saved, on_mark=lambda: None):
        self.cfg = cfg
        self.on_message, self.on_state, self.on_saved = on_message, on_state, on_saved
        self.on_mark = on_mark
        self.state = "Aus"
        self.encoder = None
        self._bad = set()
        self._slow = 0
        self.session = None
        self.wanted = False
        self.audio = AudioEngine(cfg, on_message)
        self.capture = CaptureManager(cfg, on_message, self._on_pause)
        self._cmds = queue.Queue()
        self._saves = queue.Queue()
        self._buffer = cache_dir() / "Puffer"
        shutil.rmtree(self._buffer, ignore_errors=True)
        self.audio.start()
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()
        self._pending = 0
        self._pending_lock = threading.Lock()
        self._saver = threading.Thread(target=self._save_loop, daemon=True)
        self._saver.start()

    # Befehle laufen nacheinander in einem eigenen Thread, damit die Oberfläche nie hängt
    def _loop(self):
        while True:
            fn = self._cmds.get()
            if fn is None:
                return
            try:
                fn()
            except Exception as e:
                self._set_state("Fehler")
                self.on_message("Fehler", str(e))

    def start(self):
        self.wanted = True
        self._cmds.put(self._start)

    def stop(self):
        self.wanted = False
        self._cmds.put(self._stop)

    def restart(self):
        if self.wanted:
            self._cmds.put(self._stop)
            self._cmds.put(self._start)

    def quit(self):
        self._saves.put(None)                    # angefangene Clips noch fertig speichern
        self._saver.join(90)
        self.stop()
        self._cmds.put(None)
        self._worker.join(15)
        self.audio.stop()
        shutil.rmtree(self._buffer, ignore_errors=True)

    def _set_state(self, state):
        self.state = state
        self.on_state(state)

    def _on_pause(self, paused):
        s = self.session
        if not s:
            return
        if paused:
            s.clock.pause()
        else:
            s.clock.resume()
        self._set_state("Wartet auf ein Spiel" if paused else "Aufnahme läuft")

    def _start(self):
        if self.session or not self.wanted:
            return
        self._set_state("Startet …")
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            self._set_state("FFmpeg fehlt")
            self.on_message("FFmpeg fehlt", "Installiere SpdlyClips noch einmal.")
            return
        if self.encoder in self._bad:
            self.encoder = None
        if not self.encoder:
            self.encoder = next((e for e in LABELS if e not in self._bad and probe_encoder(ffmpeg, e)), None)
        if not self.encoder:
            self._set_state("Fehler")
            self.on_message("Encoder", "FFmpeg konnte kein Video kodieren. Führe die Installation erneut aus.")
            return
        w, h = map(int, self.cfg["resolution"].split("x"))
        self.capture.start(w, h)
        self.session = Session(ffmpeg, self.encoder, self._buffer / str(time.time_ns()), w, h, self.cfg["fps"],
                               self.cfg["quality"], lambda: self.capture.latest,
                               lambda: self.cfg["clip_seconds"], self._on_fail)
        self.audio.set_clock(self.session.clock)
        self._on_pause(self.capture.paused)

    def _stop(self):
        s, self.session = self.session, None
        end = time.monotonic() + 30              # laufendes Speichern braucht Bild- und Tonpuffer noch
        while self._pending and time.monotonic() < end:
            time.sleep(0.05)
        self.capture.stop()
        self.audio.set_clock(None)
        if s:
            s.stop()
            threading.Thread(target=s.discard, daemon=True).start()
        self._set_state("Aus")

    def _on_fail(self, session, reason):
        if session is not self.session:
            return
        if reason == "encoder":
            free = shutil.disk_usage(self._buffer).free if self._buffer.exists() else 1 << 40
            if free < 200 << 20:
                self.on_message("Speicher voll", "Auf dem Laufwerk für den Puffer ist kein Platz mehr. "
                                                 "Die Aufnahme wurde gestoppt.")
                self.stop()
                return
            if self.encoder == "libx264":
                self.on_message("Aufnahme gestoppt", "FFmpeg ist abgebrochen. " + session.log_tail())
                self.stop()
                return
            self._bad.add(self.encoder)
            self.on_message("Encoder gewechselt", f"{LABELS[self.encoder]} ist ausgefallen. "
                                                  "SpdlyClips startet mit einem anderen Encoder neu.")
        else:
            self._slow += 1
            if self._slow % 3 == 2:
                self.on_message("Aufnahme zu langsam", "Dein PC kommt nicht hinterher. Wähle 30 FPS oder eine "
                                                       "kleinere Auflösung.")
        self.restart()

    def mark(self):
        """Merkt sich den aktuellen Moment für die nächsten Clips."""
        s = self.session
        if not s or s.clock.paused:
            return
        now = s.clock.now()
        s.marks = [m for m in s.marks if now - m < 330] + [now]
        self.on_mark()

    # ---------- Clip speichern ----------
    def save_clip(self):
        s = self.session
        if not s:
            self.on_message("Kein Clip", "Die Aufnahme startet gerade. Versuche es gleich noch einmal." if self.wanted
                            else "Die Aufnahme ist aus. Starte sie zuerst.")
            return
        when, at = datetime.now(), s.clock.now()
        game = None
        try:
            hwnd = win.foreground_window()
            game = games.game_of(hwnd, self.cfg["game_map"]) if hwnd else None
            target = self.capture.target
            if not game and self.cfg["source_mode"] == "window" and self.cfg["only_games"] \
                    and target and target[0] == "window":
                game = games.game_of(target[1], self.cfg["game_map"])
        except Exception:
            pass
        with self._pending_lock:
            self._pending += 1
        self._saves.put((s, at, when, game, self.cfg["clip_seconds"]))

    def _save_loop(self):
        while True:
            job = self._saves.get()
            if job is None:
                return
            s, at, when, game, seconds = job
            try:
                path = clip_path(self.cfg["output_dir"], game, when, self.cfg["game_folders"])
                path, length = s.save(seconds, path, self.audio.export_tracks, at, self.cfg["tracks_as_files"])
                self.on_saved(str(path), length)
            except ClipError as e:
                self.on_message("Clip nicht gespeichert", str(e))
            except OSError as e:
                self.on_message("Clip nicht gespeichert", f"Der Clip-Ordner ist nicht beschreibbar oder voll: {e}")
            except Exception as e:
                self.on_message("Clip nicht gespeichert", str(e))
            finally:
                with self._pending_lock:
                    self._pending -= 1
