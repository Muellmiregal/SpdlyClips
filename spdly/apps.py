# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Eigene Tonspur für jedes Programm (WASAPI Process Loopback, ab Windows 10 2004 / Windows 11)."""
import importlib.util
import os
import re
import threading
import time

import numpy as np

from . import games, win
from .timeline import RATE, Aligner, AudioRing

MAX_TRACKS = 10
NAMES = {"chrome": "Google Chrome", "firefox": "Firefox", "msedge": "Microsoft Edge", "opera": "Opera",
         "opera_gx": "Opera GX", "brave": "Brave", "vivaldi": "Vivaldi", "discord": "Discord",
         "discordptb": "Discord", "discordcanary": "Discord", "spotify": "Spotify", "steam": "Steam",
         "steamwebhelper": "Steam", "vlc": "VLC", "ts3client_win64": "TeamSpeak", "teamspeak": "TeamSpeak",
         "whatsapp": "WhatsApp", "obs64": "OBS", "explorer": "Windows"}
_native = None


def load_native():
    global _native
    if _native is None:
        from .denoise import native_file
        tag = f"cp{os.sys.version_info[0]}{os.sys.version_info[1]}"
        path = native_file("proctap", f"_native.{tag}-win_amd64.pyd")
        if not path:
            raise OSError("Baustein für einzelne Programme fehlt")
        spec = importlib.util.spec_from_file_location("_native", path)
        _native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_native)
    return _native


def track_name(exe, titles, product=games.cached_product):
    """Lesbarer Name für die Tonspur eines Programms."""
    fname = exe.replace("/", "\\").rsplit("\\", 1)[-1]
    stem = re.sub(r"(?i)\.exe$", "", fname)
    low = stem.lower()
    if low in NAMES:
        return NAMES[low]
    if low in games.JAVA:
        for t in titles:
            name = games.safe_name(games.java_title(t))
            if name:
                return name
        return "Java"
    name = games.steam_name(exe) or games.epic_name(exe) or product(exe)
    if not name or re.search(r"(?i)unreal engine|^bootstrap|microsoft® windows|^unity$|^electron$", name):
        name = re.sub(r"(?i)[-_ ]?(win64|win32|x64|x86|shipping)", "", stem)
    return games.safe_name(name) or "Programm"


def list_sessions():
    """{PID: exe-Pfad} aller Programme, die gerade Ton ausgeben. Braucht COM im aufrufenden Thread."""
    import comtypes
    from pycaw.pycaw import AudioUtilities, IAudioSessionControl2, IAudioSessionManager2
    import psutil
    managers, pids, error = [], set(), None
    devices = AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(0, 1)          # Wiedergabe, aktiv
    for i in range(devices.GetCount()):
        try:
            unk = devices.Item(i).Activate(IAudioSessionManager2._iid_, comtypes.CLSCTX_ALL, None)
            sessions = unk.QueryInterface(IAudioSessionManager2).GetSessionEnumerator()
            managers.append(sessions)
            for k in range(sessions.GetCount()):
                ctl = sessions.GetSession(k).QueryInterface(IAudioSessionControl2)
                if ctl.GetState() == 1:
                    pids.add(int(ctl.GetProcessId()))
        except Exception as e:                       # einzelnes Gerät überspringen
            error = e
    if error and not managers:
        raise error
    out = {}
    for pid in pids - {0, os.getpid()}:
        try:
            proc = psutil.Process(pid)
            try:
                exe = proc.exe()
            except psutil.AccessDenied:
                exe = proc.name()
            # Liefert schon ein Elternprozess desselben Programms Ton, ist dieser hier enthalten
            if any(p.pid in pids and p.name() == proc.name() for p in proc.parents()):
                continue
            out[pid] = exe
        except psutil.Error:
            continue
    return out


class AppTrack:
    """Nimmt den Ton eines einzelnen Prozesses auf."""

    def __init__(self, pid, exe, name, owner):
        self.pid, self.exe, self.name, self.owner = pid, exe, name, owner
        self.ring = AudioRing(2, owner.ring_seconds())
        self.align, self.gen = Aligner(), -1
        self.level = -90.0
        self.failed = None
        self.ended = None
        self.halt = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        cap = None
        try:
            cap = load_native().ProcessLoopback(self.pid)
            if not cap.is_process_specific():
                raise OSError(cap.get_last_error() or "Windows unterstützt keine einzelnen Programme")
            fmt = cap.get_format()
            floats, rate, ch = fmt["bits_per_sample"] == 32, fmt["sample_rate"], fmt["channels"]
            rs = None
            if rate != RATE:
                import soxr
                rs = soxr.ResampleStream(rate, RATE, ch, dtype="int16")
            cap.start()
            empty = 0
            while not self.halt.is_set():
                parts = []
                while len(parts) < 100:
                    raw = cap.read()
                    if not raw:
                        break
                    parts.append(raw)
                now = time.perf_counter()
                if not parts:
                    empty += 1
                    self.level = max(-90.0, self.level - 1.5)
                    self.halt.wait(0.02)
                    continue
                if empty > 4:                         # echte Tonpause: neu an der Zeitachse ausrichten
                    self.align.next = None
                empty = 0
                raw = b"".join(parts)
                if floats:
                    data = (np.clip(np.frombuffer(raw, np.float32), -1, 1) * 32767).astype(np.int16)
                else:
                    data = np.frombuffer(raw, np.int16)
                data = data.reshape(-1, ch)
                if rs is not None:
                    data = rs.resample_chunk(data).reshape(-1, ch)
                if len(data):
                    self.owner.write_app(self, now, data if ch == 2 else np.repeat(data[:, :1], 2, 1))
                self.halt.wait(0.02)
        except Exception as e:
            self.failed = str(e)
        finally:
            self.ended = time.monotonic()
            self.level = -90.0
            if cap is not None:
                try:
                    cap.stop()
                except Exception:
                    pass


class AppAudio:
    """Verwaltet die Spuren aller Programme mit Tonausgabe."""

    def __init__(self, cfg, write, ring_seconds, warn, on_discord=lambda: None):
        self.on_discord = on_discord
        self.cfg, self.write_app, self.ring_seconds, self.warn = cfg, write, ring_seconds, warn
        self.tracks = []
        self.lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(3)
        for t in self.tracks:
            t.halt.set()

    def snapshot(self):
        with self.lock:
            return list(self.tracks)

    def active(self):
        """Einzelne Programme werden auch gebraucht, um Discord aus dem Mix herauszuhalten."""
        return self.cfg["split_tracks"] or not self.cfg["discord_audio"]

    def allowed(self, name):
        return self.cfg["discord_audio"] or name != "Discord"

    @staticmethod
    def discord_running():
        """Läuft die Discord-App? Im Zweifel ja, damit nichts ungewollt aufgenommen wird."""
        import psutil
        try:
            return any((p.info["name"] or "").lower().startswith("discord") for p in psutil.process_iter(["name"]))
        except Exception:
            return True

    def _loop(self):
        if not win.IS_WIN:
            return
        import comtypes
        comtypes.CoInitialize()
        errors = 0
        while not self._stop.is_set():
            if self.discord_running():
                self.on_discord()
            try:
                self.update(list_sessions() if self.active() else {})
                errors = 0
            except Exception as e:
                errors += 1
                if errors == 5:
                    self.warn("apps", f"Programme mit Ton konnten nicht ermittelt werden: {e}")
            self._stop.wait(1)

    def update(self, sessions):
        import psutil
        keep, now = [], time.monotonic()
        for t in self.snapshot():
            if t.ended is None and (not self.active() or not self.allowed(t.name) or not psutil.pid_exists(t.pid)):
                t.halt.set()
            # Beendete Programme bleiben, bis ihr Ton aus dem Puffer gelaufen ist
            if t.ended is None or (self.active() and now - t.ended < self.ring_seconds()):
                keep.append(t)
            if t.name == "Java" and t.ended is None:  # Fenstertitel war beim Start noch leer
                try:
                    t.name = track_name(t.exe, win.titles_of(t.pid))
                except OSError:
                    pass
        running = {t.pid for t in keep}
        for pid, exe in sessions.items():
            if pid in running or len(keep) >= MAX_TRACKS:
                continue
            try:
                titles = win.titles_of(pid)
            except OSError:
                titles = []
            name = track_name(exe, titles)
            if self.allowed(name):
                keep.append(AppTrack(pid, exe, name, self))
        with self.lock:
            self.tracks = keep
        bad = next((t for t in keep if t.failed), None)
        if bad:
            self.warn("split", f"„{bad.name}“ bekommt keine eigene Tonspur: {bad.failed}. "
                               + ("Der Ton ist trotzdem im Clip." if self.cfg["discord_audio"] else
                                  "Weil Discord ausgeschlossen ist, fehlt dieser Ton im Clip."))
