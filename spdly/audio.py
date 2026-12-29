# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Systemton (WASAPI-Loopback) und Mikrofon."""
import queue
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np

from .apps import AppAudio
from .gate import FRAME, MicGate, level_db
from .timeline import RATE, Aligner, AudioRing


def to_stereo(data):
    ch = data.shape[1]
    if ch == 2:
        return data
    if ch == 1:
        return np.repeat(data, 2, axis=1)
    f = data.astype(np.float32)
    left, right = f[:, 0].copy(), f[:, 1].copy()
    if ch >= 6:                                   # 5.1 / 7.1 zusammenmischen
        left += 0.7 * f[:, 2]
        right += 0.7 * f[:, 2]
        for i in range(4, ch - 1, 2):
            left += 0.6 * f[:, i]
            right += 0.6 * f[:, i + 1]
    return np.clip(np.stack([left, right], 1), -32768, 32767).astype(np.int16)


class _Track:
    """Ein Tonkanal: Gerät -> 48 kHz -> Zeitachse."""

    def __init__(self, rate, channels):
        import soxr
        self.channels = channels
        self.rs = None if rate == RATE else soxr.ResampleStream(rate, RATE, channels, dtype="int16")
        self.align = Aligner()

    def convert(self, raw):
        data = np.frombuffer(raw, np.int16).reshape(-1, self.channels)
        if self.rs is not None:
            data = self.rs.resample_chunk(data).reshape(-1, self.channels)
        return data


class AudioEngine:
    def __init__(self, cfg, on_message):
        self.cfg = cfg
        self.on_message = on_message
        self.system_ring = AudioRing(2, self.ring_seconds())
        self.mic_ring = AudioRing(1, self.ring_seconds())
        self.gate = MicGate(cfg)
        self.clock = None
        self.devices = []
        self.mic_ok = False
        self._q = queue.Queue(maxsize=2000)
        self._stop = threading.Event()
        self._restart = threading.Event()
        self._gen = 0
        self._mic_rest = np.zeros(0, np.int16)
        self._tap = None
        self._warned = set()
        self.system_level = -90.0
        self.apps = AppAudio(cfg, self._write_app, self.ring_seconds, self._warn, self._note_discord)
        self._discord = []                               # Aufnahmezeiten, zu denen Discord lief
        self._threads = [threading.Thread(target=self._process_loop, daemon=True),
                         threading.Thread(target=self._device_loop, daemon=True)]

    def ring_seconds(self):
        return self.cfg["clip_seconds"] + 25

    def _note_discord(self):
        clock = self.clock
        at = clock.at(time.perf_counter()) if clock else None
        if at is not None:
            self._discord = [t for t in self._discord if at - 340 < t <= at] + [at]

    def _exclude_discord(self, start, seconds):
        """Der fertige PC-Ton darf nur benutzt werden, wenn Discord in der ganzen Zeit nicht lief."""
        return not self.cfg["discord_audio"] and any(start - 5 <= t <= start + seconds + 5 for t in self._discord)

    def _rings(self):
        return [self.system_ring, self.mic_ring] + [t.ring for t in self.apps.snapshot()]

    def start(self):
        self.apps.start()
        for t in self._threads:
            t.start()

    def stop(self):
        self._stop.set()
        self._restart.set()
        self.apps.stop()
        for t in self._threads:
            t.join(3)

    def restart(self):
        self._restart.set()

    def set_clock(self, clock):
        """Neue Aufnahme: Ringpuffer leeren und neue Zeitachse verwenden."""
        self.clock = None
        self._discord = []
        time.sleep(0.03)
        for ring in self._rings():
            with ring._lock:
                ring.end = 0
        self._gen += 1
        self.clock = clock

    def _warn(self, key, text):
        if key not in self._warned:
            self._warned.add(key)
            self.on_message("Ton", text)

    # ---------- Geräte ----------
    def _device_loop(self):
        com = False
        try:
            import comtypes
            comtypes.CoInitialize()
            com = True
        except Exception:
            pass
        try:
            while not self._stop.is_set():
                self._restart.clear()
                try:
                    self._run_devices()
                except Exception as e:
                    self._warn("engine", f"Ton konnte nicht gestartet werden: {e}")
                    self._restart.wait(3)
        finally:
            if com:
                comtypes.CoUninitialize()

    @staticmethod
    def _default_ids():
        """Kennungen der aktuellen Windows-Standardgeräte."""
        out = []
        try:
            from pycaw.pycaw import AudioUtilities
        except Exception:
            return None
        for fn in (AudioUtilities.GetSpeakers, AudioUtilities.GetMicrophone):
            try:
                dev = fn()
                out.append(dev.id if hasattr(dev, "id") else dev.GetId())
            except Exception:
                out.append(None)
        return out

    def _run_devices(self):
        import pyaudiowpatch as pa
        p = pa.PyAudio()
        streams = []
        try:
            ids = self._default_ids()
            self.devices = [d["name"] for d in p.get_device_info_generator_by_host_api(
                                host_api_type=pa.paWASAPI)
                            if d["maxInputChannels"] > 0 and not d.get("isLoopbackDevice")]
            watch = []
            if self.cfg["system_audio"]:
                try:
                    watch.append(self._open_loopback(pa, p, streams))
                    self._warned.discard("sys")
                except Exception as e:
                    self._warn("sys", f"Der Systemton kann nicht aufgenommen werden: {e}")
            self.mic_ok = False
            if self.cfg["mic_mode"] != "off":
                try:
                    watch.append(self._open_mic(pa, p, streams))
                    self.mic_ok = True
                    self._warned.discard("mic")
                except Exception:
                    self._warn("mic", "Kein Mikrofon gefunden. Prüfe, ob es angeschlossen ist und "
                                      "ob Windows Apps den Zugriff darauf erlaubt.")
            tick = 0
            while not self._restart.wait(1):
                tick += 1
                for ring in self._rings():
                    ring.resize(self.ring_seconds())
                if any(not s.is_active() for s in watch):
                    break
                if tick % 2 == 0 and self._default_ids() != ids:
                    break                          # Headset gewechselt
                if not watch and tick > 5 and (self.cfg["system_audio"] or self.cfg["mic_mode"] != "off"):
                    break                          # Gerät fehlt, erneut versuchen
        finally:
            self.mic_ok = False
            self.gate.level = -90.0
            for s in streams:
                try:
                    s.close()
                except Exception:
                    pass
            p.terminate()

    def _callback(self, pa, kind, track):
        def cb(data, _n, _info, _status):
            try:
                self._q.put_nowait((kind, track, time.perf_counter(), data))
            except queue.Full:
                pass
            return None, pa.paContinue
        return cb

    def _open_loopback(self, pa, p, streams):
        dev = p.get_default_wasapi_loopback()
        rate, ch = int(dev["defaultSampleRate"]), int(dev["maxInputChannels"])
        # Lautlose Wiedergabe, damit Windows auch bei Stille durchgehend Daten liefert
        try:
            api = p.get_host_api_info_by_type(pa.paWASAPI)
            out = p.get_device_info_by_index(api["defaultOutputDevice"])
            och = int(out["maxOutputChannels"])
            streams.append(p.open(format=pa.paInt16, channels=och, rate=int(out["defaultSampleRate"]),
                                  output=True, output_device_index=out["index"], frames_per_buffer=960,
                                  stream_callback=lambda _d, n, _i, _s: (bytes(n * och * 2), pa.paContinue)))
        except Exception:
            pass
        s = p.open(format=pa.paInt16, channels=ch, rate=rate, input=True, input_device_index=dev["index"],
                   frames_per_buffer=rate // 100, stream_callback=self._callback(pa, "sys", _Track(rate, ch)))
        streams.append(s)
        return s

    def _open_mic(self, pa, p, streams):
        api = p.get_host_api_info_by_type(pa.paWASAPI)
        dev = None
        wanted = self.cfg["mic_device"]
        if wanted:
            dev = next((d for d in p.get_device_info_generator_by_host_api(host_api_type=pa.paWASAPI)
                        if d["name"] == wanted and d["maxInputChannels"] > 0), None)
            if dev is None:
                self._warn("mic:" + wanted, f"„{wanted}“ fehlt. Es wird das Standard-Mikrofon benutzt.")
        if dev is None:
            dev = p.get_device_info_by_index(api["defaultInputDevice"])
        rate, ch = int(dev["defaultSampleRate"]), int(dev["maxInputChannels"])
        s = p.open(format=pa.paInt16, channels=ch, rate=rate, input=True, input_device_index=dev["index"],
                   frames_per_buffer=rate // 100, stream_callback=self._callback(pa, "mic", _Track(rate, ch)))
        streams.append(s)
        return s

    # ---------- Verarbeitung ----------
    def _process_loop(self):
        while not self._stop.is_set():
            try:
                kind, track, t, raw = self._q.get(timeout=0.3)
            except queue.Empty:
                continue
            try:
                (self.feed_system if kind == "sys" else self.feed_mic)(track, t, raw)
            except Exception as e:
                self._warn("proc", f"Fehler bei der Tonverarbeitung: {e}")

    def _position(self, track, t, n):
        clock = self.clock
        at = clock.at(t) if clock else None
        if at is None:
            track.align.next = None
            return None
        if getattr(track, "gen", None) != self._gen:
            track.gen = self._gen
            track.align = Aligner()
        return track.align.place(at, n)

    def feed_system(self, track, t, raw):
        data = to_stereo(track.convert(raw))
        if len(data):
            self.system_level = max(level_db(data), self.system_level - 1.5)
        pos = self._position(track, t, len(data))
        if pos is not None:
            self.system_ring.write(pos, data)

    def _write_app(self, track, t, data):
        track.level = max(level_db(data), track.level - 1.5)
        pos = self._position(track, t, len(data))
        if pos is not None:
            track.ring.write(pos, data)

    def feed_mic(self, track, t, raw):
        data = track.convert(raw)
        # Viele Headsets liefern Stereo mit nur einem belegten Kanal: lautesten nehmen
        if data.shape[1] > 1 and len(data):
            data = data[:, int(np.argmax(np.abs(data.astype(np.int32)).sum(0)))]
        else:
            data = data.reshape(-1)
        pos = self._position(track, t, len(data))
        start = None if pos is None else pos - len(self._mic_rest)
        data = np.concatenate([self._mic_rest, data])
        n = len(data) // FRAME
        for i in range(n):
            out = self.gate.process(None if start is None else start + i * FRAME,
                                    data[i * FRAME:(i + 1) * FRAME])
            if out is None:
                continue
            if out[0] is not None and self.clock is not None:
                self.mic_ring.write(out[0], out[1].reshape(-1, 1))
            if self._tap is not None:
                self._tap.append(out[1])
        self._mic_rest = data[n * FRAME:]

    # ---------- Export und Test ----------
    def _mix(self, sys_part, mic_part):
        mix = sys_part.astype(np.float32) * (self.cfg["system_volume"] / 100)
        mix = mix + mic_part.astype(np.float32) * (self.cfg["mic_volume"] / 100)
        return np.clip(mix, -32768, 32767).astype(np.int16)

    def _write_wav(self, path, start, seconds, render):
        pos, total = round(start * RATE), round(seconds * RATE)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            for off in range(0, total, RATE * 10):
                n = min(RATE * 10, total - off)
                w.writeframes(render(pos + off, n).tobytes())

    def export_tracks(self, folder, stamp, start, seconds):
        """Schreibt alle Tonspuren als WAV und liefert [(Name, Datei)]. Die erste ist der fertige Mix."""
        use_sys, use_mic = self.cfg["system_audio"], self.cfg["mic_mode"] != "off"
        if not use_sys and not use_mic:
            return []
        silent = np.zeros((1, 1), np.int16)
        apps = [t for t in self.apps.snapshot() if self.apps.allowed(t.name)] if use_sys else []

        exclude = self._exclude_discord(start, seconds)

        def pc_sound(p, n):
            if not exclude:
                return self.system_ring.read(p, n)
            # Ohne Discord: Mix aus den einzelnen Programmen statt aus dem fertigen PC-Ton
            total = np.zeros((n, 2), np.int32)
            for t in apps:
                total += t.ring.read(p, n)
            return np.clip(total, -32768, 32767).astype(np.int16)

        jobs = [("Alles zusammen", lambda p, n: self._mix(
            pc_sound(p, n) if use_sys else silent.repeat(n, 0).repeat(2, 1),
            self.mic_ring.read(p, n) if use_mic else silent))]
        if self.cfg["split_tracks"]:
            if use_mic:
                jobs.append(("Mikrofon", lambda p, n: self._mix(silent.repeat(2, 1), self.mic_ring.read(p, n))))
            groups = {}
            pos, total = round(start * RATE), round(seconds * RATE)
            missing = False
            for t in apps:
                missing |= bool(t.failed)
                if any(np.abs(t.ring.read(pos + o, min(RATE * 10, total - o)).astype(np.int32)).max(initial=0) > 30
                       for o in range(0, total, RATE * 10)):
                    groups.setdefault(t.name, []).append(t.ring)

            def app_render(rings):
                return lambda p, n: np.clip(sum(r.read(p, n).astype(np.int32) for r in rings),
                                            -32768, 32767).astype(np.int16)
            jobs += [(name, app_render(rings)) for name, rings in sorted(groups.items())]
            if use_sys and not exclude and (missing or not groups):
                jobs.append(("PC-Ton gesamt", self.system_ring.read))
        out = []
        for i, (name, render) in enumerate(jobs):
            path = Path(folder) / f"{stamp}_{i}.wav"
            self._write_wav(path, start, seconds, render)
            out.append((name, path))
        return out

    def mic_test(self, seconds=4):
        """Nimmt kurz auf und liefert die WAV-Datei so, wie man im Clip klingt."""
        self._tap = []
        time.sleep(seconds + 0.25)
        parts, self._tap = self._tap, None
        if not parts:
            return None
        mono = np.concatenate(parts).reshape(-1, 1)
        path = Path(tempfile.gettempdir()) / "spdly_mikrofontest.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(self._mix(np.zeros((len(mono), 2), np.int16), mono).tobytes())
        return path
