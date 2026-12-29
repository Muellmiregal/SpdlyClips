# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Clips finden, abspielen, mischen und schneiden."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import wave
from collections import namedtuple
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from .config import cache_dir
from .games import OTHER
from . import effects as fx
from .recorder import LOW_PRIO, NO_WINDOW, ClipError, encoder_args, mark_args, pixel_filter
from .timeline import RATE

Clip = namedtuple("Clip", "path when game size mtime")
STAMP = re.compile(r"(\d{4}-\d\d-\d\d)_(\d\d-\d\d-\d\d)")
THUMB_W, THUMB_H = 384, 216
MIX, TOTAL = "Alles zusammen", "PC-Ton gesamt"


# ---------- Galerie ----------
def scan(folder):
    """Alle Clips im Clip-Ordner, neueste zuerst."""
    root, out = Path(folder), []
    for base, _, files in os.walk(root):
        for name in files:
            if not name.lower().endswith(".mp4") or name.lower().endswith(".part.mp4"):
                continue
            path = Path(base) / name
            try:
                st = path.stat()
            except OSError:
                continue
            m = STAMP.search(name)
            try:
                when = datetime.strptime("_".join(m.groups()), "%Y-%m-%d_%H-%M-%S")
            except (AttributeError, ValueError):
                when = datetime.fromtimestamp(st.st_mtime)
            rel = path.relative_to(root).parts
            game = rel[0] if len(rel) > 1 else (name[:m.start()].rstrip("_") if m else "")
            out.append(Clip(path, when, OTHER if game in ("", "Clip") else game, st.st_size, st.st_mtime))
    return sorted(out, key=lambda c: c.when, reverse=True)


def day_title(day, today):
    names = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
    months = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
              "November", "Dezember")
    text = f"{day.day}. {months[day.month - 1]} {day.year}"
    delta = (today - day).days
    return f"Heute, {text}" if delta == 0 else f"Gestern, {text}" if delta == 1 else f"{names[day.weekday()]}, {text}"


def _letterbox(bgr, w, h):
    f = min(w / bgr.shape[1], h / bgr.shape[0])
    nw, nh = max(1, round(bgr.shape[1] * f)), max(1, round(bgr.shape[0] * f))
    out = np.zeros((h, w, 3), np.uint8)
    x, y = (w - nw) // 2, (h - nh) // 2
    out[y:y + nh, x:x + nw] = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA)
    return out


def thumbnail(clip):
    """(JPG-Pfad, Länge in Sekunden), beides wird zwischengespeichert."""
    key = hashlib.sha1(f"{clip.path}|{clip.mtime}|{clip.size}".encode("utf-8", "surrogatepass")).hexdigest()
    folder = cache_dir() / "Vorschau"
    jpg, meta = folder / f"{key}.jpg", folder / f"{key}.json"
    try:
        return jpg, json.loads(meta.read_text())["seconds"]
    except (OSError, ValueError, KeyError):
        pass
    cap = cv2.VideoCapture(str(clip.path), cv2.CAP_FFMPEG)
    try:
        fps, n = cap.get(cv2.CAP_PROP_FPS) or 30, cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if n > 2:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * 0.6))
        ok, img = cap.read()
    finally:
        cap.release()
    if not ok:
        return None, 0
    folder.mkdir(parents=True, exist_ok=True)
    jpg.write_bytes(cv2.imencode(".jpg", _letterbox(img, THUMB_W, THUMB_H), [cv2.IMWRITE_JPEG_QUALITY, 85])[1])
    meta.write_text(json.dumps({"seconds": n / fps}))
    return jpg, n / fps


def clean_thumbnails(clips):
    """Löscht Vorschaubilder von Clips, die es nicht mehr gibt."""
    keep = {hashlib.sha1(f"{c.path}|{c.mtime}|{c.size}".encode("utf-8", "surrogatepass")).hexdigest() for c in clips}
    for f in (cache_dir() / "Vorschau").glob("*.*"):
        if f.stem not in keep:
            f.unlink(missing_ok=True)


# ---------- Abspielen ----------
class Track:
    def __init__(self, name, data):
        self.name, self.data = name, data
        self.on, self.volume = True, 100
        step = max(1, len(data) // 1200)
        n = len(data) // step
        # Hüllkurve für die Anzeige, blockweise, damit wenig Speicher nötig ist
        self.peaks = np.array([np.abs(data[i * step:(i + 1) * step:4].astype(np.int32)).max(initial=0)
                               for i in range(n)], np.float32) / 32768


class Media:
    """Ein geöffneter Clip mit allen Tonspuren."""

    def __init__(self, path, ffmpeg):
        self.path, self.ffmpeg = Path(path), ffmpeg
        self.dir = cache_dir() / "Schnitt" / str(time.time_ns())
        self.dir.mkdir(parents=True, exist_ok=True)
        cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
        self.fps = cap.get(cv2.CAP_PROP_FPS) or 30
        self.frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        if self.frames < 1:
            raise ClipError("Dieses Video lässt sich nicht öffnen.")
        self.fps = round(self.fps) if abs(self.fps - round(self.fps)) < 0.02 else self.fps
        self.seconds = self.frames / self.fps
        self.mix, self.tracks = None, []
        self.custom = False
        self.effects, self.marks = [], []
        self.map = fx.TimeMap(self.seconds)
        self._load_audio()

    def update_effects(self):
        """Nach jeder Änderung an den Effekten aufrufen."""
        self.map = fx.TimeMap(self.seconds, self.effects)

    def load_music(self, path):
        """Liest eine Musikdatei als Samples ein (höchstens 10 Minuten)."""
        out = self.dir / f"musik_{time.time_ns()}.pcm"
        r = subprocess.run([self.ffmpeg, "-y", "-v", "error", "-i", str(path), "-map", "0:a:0", "-t", "600", "-ac", "2",
                            "-ar", str(RATE), "-f", "s16le", str(out)], stdin=subprocess.DEVNULL, capture_output=True,
                           creationflags=NO_WINDOW)
        if r.returncode or not out.exists() or out.stat().st_size < 4:
            raise ClipError("Diese Musikdatei lässt sich nicht lesen.")
        return np.memmap(out, np.int16, "r").reshape(-1, 2)

    def render_out(self, out_pos, n, only=None, music=True):
        """Ton im fertigen Clip: mit Zeitlupe und Musik. Positionen zählen in Ausgabe-Samples."""
        if self.map.identity:
            mix = self.render(out_pos, n, only)
        else:
            pos = self.map.to_src((out_pos + np.arange(n)) / RATE) * RATE
            lo = int(pos[0])
            block = self.render(lo, int(pos[-1]) - lo + 2, only).astype(np.float32)
            i = pos.astype(np.int64) - lo
            f = (pos - pos.astype(np.int64)).astype(np.float32)[:, None]
            mix = block[i] * (1 - f) + block[i + 1] * f
        if music and only is None and any(e.kind == "musik" for e in self.effects):
            mix = mix + fx.mix_music(self.effects, self.map, out_pos, n, RATE)
        return np.clip(mix, -32768, 32767).astype(np.int16)

    def _load_audio(self):
        info = subprocess.run([self.ffmpeg, "-hide_banner", "-i", str(self.path)], stdin=subprocess.DEVNULL,
                              capture_output=True, creationflags=NO_WINDOW).stderr.decode("utf-8", "replace")
        found = re.search(r"SpdlyClips-Marken:([\d.;]+)", info)
        if found:
            self.marks = [float(m) for m in found.group(1).split(";") if re.fullmatch(r"\d+\.?\d*", m)]
        names, current = [], None
        for line in info.splitlines():
            if re.match(r"\s*Stream #0:\d+", line):
                current = None
                if " Audio:" in line:
                    names.append(f"Tonspur {len(names) + 1}")
                    current = len(names) - 1
            m = re.match(r"\s+(handler_name|title)\s*:\s*(.+)", line)
            if m and current is not None and m.group(2).strip().lower() not in ("soundhandler", ""):
                names[current] = m.group(2).strip()
        if not names:
            return
        files = [self.dir / f"{i}.pcm" for i in range(len(names))]
        cmd = [self.ffmpeg, "-y", "-v", "error", "-i", str(self.path)]
        for i, f in enumerate(files):
            cmd += ["-map", f"0:a:{i}", "-ac", "2", "-ar", str(RATE), "-f", "s16le", str(f)]
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, creationflags=NO_WINDOW)
        if r.returncode:
            raise ClipError("Der Ton lässt sich nicht lesen: " + r.stderr.decode("utf-8", "ignore")[-200:])
        tracks = []
        for name, f in zip(names, files):
            data = np.memmap(f, np.int16, "r").reshape(-1, 2) if f.stat().st_size >= 4 else np.zeros((0, 2), np.int16)
            tracks.append(Track(name, data))
        if len(tracks) > 1 and tracks[0].name == MIX:
            self.mix, self.tracks = tracks[0], tracks[1:]
            # „PC-Ton gesamt“ enthält alle Programme. Zusammen mit deren Spuren wäre der Ton doppelt.
            if any(t.name not in (TOTAL, "Mikrofon") for t in self.tracks):
                for t in self.tracks:
                    t.on = t.name != TOTAL
        else:
            self.mix, self.tracks = tracks[0], tracks[:]
            for t in self.tracks[1:]:
                t.on = False

    def render(self, pos, n, only=None):
        """Mischt n Samples ab pos. Ohne eigene Änderungen wird der Original-Mix benutzt."""
        out = np.zeros((n, 2), np.float32)
        chosen = [(only, only.volume)] if only else \
            [(t, t.volume) for t in self.tracks if t.on] if self.custom else [(self.mix, 100)] if self.mix else []
        for t, volume in chosen:
            part = t.data[max(pos, 0):max(pos + n, 0)]
            if len(part):
                off = max(-pos, 0)
                out[off:off + len(part)] += part * np.float32(volume / 100)
        return np.clip(out, -32768, 32767).astype(np.int16)

    def reset(self):
        self.custom = False
        multi = any(t.name not in (TOTAL, "Mikrofon") for t in self.tracks)
        for i, t in enumerate(self.tracks):
            t.volume = 100
            t.on = (t.name != TOTAL or not multi) if self.mix not in self.tracks else i == 0

    def close(self):
        for e in self.effects:
            e.music = None
        for t in [self.mix, *self.tracks]:
            if t is not None:
                t.data = np.zeros((0, 2), np.int16)
        shutil.rmtree(self.dir, ignore_errors=True)


class Player:
    """Ton gibt den Takt vor, das Bild richtet sich danach."""

    def __init__(self, media):
        self.media = media
        self.playing = False
        self.end = media.seconds
        self._pos = 0
        self._wall = 0.0
        self._lock = threading.Lock()
        self._pa = self._stream = None
        self._latency = 0.0
        self._lead = 0

    def time(self):
        with self._lock:
            pos = self._pos
            shift = 0
            if self.playing and self._stream is None:
                shift = time.perf_counter() - self._wall
            elif self.playing:
                shift = -min(self._latency, self._lead / RATE)
        if shift:
            tmap = self.media.map
            pos = float(tmap.to_src(max(0.0, float(tmap.to_out(pos / RATE)) + shift))) * RATE
        return min(max(pos / RATE, 0), self.media.seconds)

    def _callback(self, _in, n, _info, _status):
        try:
            tmap = self.media.map
            with self._lock:
                out = round(float(tmap.to_out(self._pos / RATE)) * RATE)
                self._pos = round(float(tmap.to_src((out + n) / RATE)) * RATE) if not tmap.identity else self._pos + n
                self._lead += n
            return self.media.render_out(out, n).tobytes(), 0        # 0 = weiter
        except Exception:
            return bytes(n * 4), 0

    def play(self):
        if self.playing:
            return
        if self.time() >= self.end - 0.02:
            self.seek(0)
        self._lead = 0
        try:
            import pyaudiowpatch as pa
            self._pa = pa.PyAudio()
            self._stream = self._pa.open(format=pa.paInt16, channels=2, rate=RATE, output=True,
                                         frames_per_buffer=1024, stream_callback=self._callback)
            self._latency = self._stream.get_output_latency()
        except Exception:
            self._close_stream()                                  # ohne Tongerät läuft das Bild trotzdem
        self._wall = time.perf_counter()
        self.playing = True

    def _close_stream(self):
        stream, self._stream = self._stream, None
        pa, self._pa = self._pa, None
        try:
            if stream:
                stream.close()
        except Exception:
            pass
        if pa:
            pa.terminate()

    def pause(self):
        if not self.playing:
            return
        t = self.time()
        self.playing = False
        self._close_stream()
        with self._lock:
            self._pos = int(t * RATE)

    def seek(self, t):
        with self._lock:
            self._pos = int(min(max(t, 0), self.media.seconds) * RATE)
            self._wall = time.perf_counter()
            self._lead = 0


class FrameReader:
    """Liest Einzelbilder im Hintergrund. Es zählt immer nur der neueste Wunsch."""

    def __init__(self, media, on_frame):
        self.media, self.path, self.on_frame = media, str(media.path), on_frame
        self._want = None
        self._cond = threading.Condition()
        self._stop = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def request(self, index, width, height):
        with self._cond:
            self._want = (index, width, height)
            self._cond.notify()

    def close(self):
        with self._cond:
            self._stop = True
            self._cond.notify()
        self._thread.join(3)

    def _run(self):
        cap = cv2.VideoCapture(self.path, cv2.CAP_FFMPEG)
        nxt = 0                                                   # Index, den read() als Nächstes liefert
        last = None
        try:
            while True:
                with self._cond:
                    while self._want is None and not self._stop:
                        self._cond.wait()
                    if self._stop:
                        return
                    (index, w, h), self._want = self._want, None
                if index == nxt - 1 and last is not None:
                    img = last
                else:
                    if not nxt <= index <= nxt + 20:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, index)
                        nxt = index
                    ok = True
                    while ok and nxt < index:
                        ok = cap.grab()
                        nxt += 1
                    ok, img = cap.read() if ok else (False, None)
                    nxt += 1
                    if not ok:
                        nxt = 1 << 40                             # nächster Zugriff sucht neu
                        continue
                    last = img
                t, effects = (index + 0.5) / self.media.fps, list(self.media.effects)
                shown = fx.zoom_frame(img, effects, t)
                f = min(w / img.shape[1], h / img.shape[0])
                size = (max(2, int(img.shape[1] * f)), max(2, int(img.shape[0] * f)))
                small = cv2.resize(shown, size, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
                small = fx.draw_text(small, effects, t)
                self.on_frame(index, cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        finally:
            cap.release()


def film_strip(path, frames, count, height, stop):
    """Kleine Bilder für die Zeitleiste."""
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    out = []
    try:
        for i in range(count):
            if stop():
                return []
            cap.set(cv2.CAP_PROP_POS_FRAMES, int((i + 0.5) / count * frames))
            ok, img = cap.read()
            if ok:
                w = max(2, round(img.shape[1] * height / img.shape[0]))
                out.append(cv2.cvtColor(cv2.resize(img, (w, height), interpolation=cv2.INTER_AREA),
                                        cv2.COLOR_BGR2RGB))
    finally:
        cap.release()
    return out


# ---------- Schneiden ----------
def variant_path(src, kind):
    """Freier Dateiname wie „…_Schnitt.mp4“ oder „…_Discord_2.mp4“."""
    base = re.sub(r"_(Schnitt|Discord)(_\d+)?$", "", src.stem)
    path, n = src.with_name(f"{base}_{kind}.mp4"), 2
    while path.exists():
        path, n = src.with_name(f"{base}_{kind}_{n}.mp4"), n + 1
    return path


def sound_folder(clip):
    """Ordner mit den WAV-Dateien eines Clips."""
    return clip.with_name(clip.stem + "_Tonspuren")


def _write_wav(path, total, render):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        for off in range(0, total, RATE * 10):
            w.writeframes(render(off, min(RATE * 10, total - off)).tobytes())


def _audio_args(names, first_input):
    args = []
    for i, name in enumerate(names):
        args += ["-map", f"{first_input + i}:a", f"-metadata:s:a:{i}", f"title={name}", f"-metadata:s:a:{i}",
                 f"handler_name={name}", f"-disposition:a:{i}", "default" if i == 0 else "0"]
    return args


def _run(cmd, folder, count, on_progress, cancelled):
    """Startet FFmpeg mit Fortschritt. False bei Abbruch."""
    with open(folder / "export.log", "w+b") as log, \
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log, cwd=folder,
                             creationflags=NO_WINDOW | LOW_PRIO) as proc:
        for line in proc.stdout:
            if cancelled():
                proc.kill()
                break
            m = re.match(rb"frame=\s*(\d+)", line)
            if m:
                on_progress(min(1.0, int(m.group(1)) / count))
        proc.wait()
        if cancelled():
            return False
        if proc.returncode:
            log.seek(0)
            raise ClipError("FFmpeg-Fehler: " + log.read().decode("utf-8", "ignore").strip()[-300:])
    return True


def _remove(files):
    for f in files:
        try:
            f.unlink(missing_ok=True)
        except OSError:
            pass


def _range(media, first, last):
    """FFmpeg-Eingabe, die genau bei Bild `first` beginnt."""
    start = max(0.0, (first - 0.5) / media.fps) if first else 0.0
    return ["-ss", f"{start:.6f}", "-i", str(media.path)]


def _has_sound(media):
    return any(e.kind == "musik" for e in media.effects) or media.mix is not None and (not media.custom or any(t.on for t in media.tracks))


def export_cut(media, first, last, encoder, quality, keep_tracks, on_progress, cancelled):
    """Speichert die Bilder first bis last (ohne last) mit dem gewählten Ton als neuen Clip."""
    dst = variant_path(media.path, "Schnitt")
    if media.effects:
        return _render_effects(media, first, last, dst, encoder, quality, keep_tracks, on_progress, cancelled)
    part = dst.with_name(dst.stem + ".part.mp4")
    count = last - first
    pos, total = round(first / media.fps * RATE), round(count / media.fps * RATE)
    jobs = []
    if _has_sound(media):
        jobs.append((MIX, None))
        if keep_tracks:
            jobs += [(t.name, t) for t in media.tracks if t.on and t is not media.mix]
    wavs = [media.dir / f"export_{i}.wav" for i in range(len(jobs))]
    try:
        for wav, (_, track) in zip(wavs, jobs):
            _write_wav(wav, total, lambda off, n, track=track: media.render(pos + off, n, track))
        cmd = [media.ffmpeg, "-y", "-v", "error", "-progress", "pipe:1", *_range(media, first, last)]
        for wav in wavs:
            cmd += ["-i", str(wav)]
        cmd += ["-map", "0:v:0", "-vf", "setpts=PTS-STARTPTS," + pixel_filter(encoder), "-frames:v", str(count),
                "-r", str(media.fps), *encoder_args(encoder, quality), *_audio_args([n for n, _ in jobs], 1),
                *mark_args([m - first / media.fps for m in media.marks if first <= m * media.fps < last])]
        if jobs:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        if not _run([*cmd, "-movflags", "+faststart", str(part)], media.dir, count, on_progress, cancelled):
            return None
        os.replace(part, dst)
        return dst
    finally:
        _remove([part, *wavs])


def _render_effects(media, first, last, dst, encoder, quality, keep_tracks, on_progress, cancelled):
    """Rechnet Zeitlupe, Zoom, Text und Musik Bild für Bild in einen neuen Clip."""
    part = dst.with_name(dst.stem + ".part.mp4")
    tmap, fps = media.map, media.fps
    a, b = float(tmap.to_out(first / fps)), float(tmap.to_out(last / fps))
    count = max(1, round((b - a) * fps))
    pos, total = round(a * RATE), round(count / fps * RATE)
    jobs = []
    if _has_sound(media):
        jobs.append((MIX, lambda off, n: media.render_out(pos + off, n)))
        if keep_tracks:
            jobs += [(t.name, lambda off, n, t=t: media.render_out(pos + off, n, t))
                     for t in media.tracks if t.on and t is not media.mix]
            if any(e.kind == "musik" for e in media.effects):
                jobs.append(("Musik", lambda off, n: np.clip(
                    fx.mix_music(media.effects, tmap, pos + off, n, RATE), -32768, 32767).astype(np.int16)))
    wavs = [media.dir / f"effekt_{i}.wav" for i in range(len(jobs))]
    cap = cv2.VideoCapture(str(media.path), cv2.CAP_FFMPEG)
    proc = None
    try:
        for wav, (_, render) in zip(wavs, jobs):
            _write_wav(wav, total, render)
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        marks = [float(tmap.to_out(m)) - a for m in media.marks if first <= m * fps < last]
        cmd = [media.ffmpeg, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps),
               "-i", "-"]
        for wav in wavs:
            cmd += ["-i", str(wav)]
        cmd += ["-map", "0:v:0", "-vf", pixel_filter(encoder), "-r", str(fps), *encoder_args(encoder, quality),
                *_audio_args([n for n, _ in jobs], 1), *mark_args(marks)]
        if jobs:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        with open(media.dir / "effekte.log", "w+b") as log:
            proc = subprocess.Popen([*cmd, "-movflags", "+faststart", str(part)], stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL, stderr=log, creationflags=NO_WINDOW | LOW_PRIO)
            cap.set(cv2.CAP_PROP_POS_FRAMES, first)
            nxt, img = first, None
            try:
                for i in range(count):
                    if cancelled():
                        return None
                    t = float(tmap.to_src(a + (i + 0.5) / fps))
                    index = min(max(int(t * fps), first), last - 1)
                    while nxt <= index:
                        ok, new = cap.read()
                        nxt += 1
                        if ok:
                            img = new
                    if img is None:
                        raise ClipError("Das Video lässt sich nicht lesen.")
                    shown = fx.draw_text(fx.zoom_frame(img, media.effects, t).copy(), media.effects, t)
                    proc.stdin.write(memoryview(np.ascontiguousarray(shown)).cast("B"))
                    if i % 5 == 0:
                        on_progress((i + 1) / count)
                proc.stdin.close()
            except (BrokenPipeError, OSError):
                pass                                              # Grund steht im Protokoll
            if proc.wait():
                log.seek(0)
                raise ClipError("FFmpeg-Fehler: " + log.read().decode("utf-8", "ignore").strip()[-300:])
        os.replace(part, dst)
        on_progress(1.0)
        return dst
    finally:
        cap.release()
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        if proc and proc.stdin and not proc.stdin.closed:
            try:
                proc.stdin.close()
            except OSError:
                pass
        _remove([part, *wavs])


def small_plan(limit_bytes, seconds, width, height, fps, sound):
    """(Video-Bitrate, Höhe, FPS), mit denen der Clip unter das Limit passt."""
    audio = 96_000 if sound else 0
    video = limit_bytes * 8 * 0.95 / seconds - audio
    if video < 120_000:
        raise ClipError("Die Auswahl ist zu lang für dieses Limit. Kürze sie oder stelle in den Einstellungen "
                        "ein höheres Upload-Limit ein.")
    video = min(video, 25_000_000)
    fps = 30 if fps > 30 and video < 2_500_000 else fps
    ratio = width / height
    out = 240
    for h in (360, 480, 720, 1080, 1440, 2160):
        if h <= height and video >= h * h * ratio * fps * 0.045:    # Bits, die ein Bildpunkt mindestens braucht
            out = h
    return int(video), min(out, height), fps


def export_small(media, first, last, limit_mb, on_progress, cancelled, dst=None):
    """Clip mit einer Tonspur, garantiert kleiner als limit_mb."""
    dst = dst or variant_path(media.path, "Discord")
    if media.effects:                                             # erst Effekte in hoher Qualität, dann verkleinern
        full = _render_effects(media, first, last, media.dir / "effekte.mp4", "libx264", 14, False,
                               lambda v: on_progress(v * 0.4), cancelled)
        if full is None:
            return None
        inner = Media(full, media.ffmpeg)
        try:
            return export_small(inner, 0, inner.frames, limit_mb, lambda v: on_progress(0.4 + v * 0.6), cancelled, dst)
        finally:
            inner.close()
            _remove([full])
    part = dst.with_name(dst.stem + ".part.mp4")
    limit, count = limit_mb * 1_000_000, last - first
    seconds = count / media.fps
    sound, wav = _has_sound(media), media.dir / "export_0.wav"
    cap = cv2.VideoCapture(str(media.path), cv2.CAP_FFMPEG)
    width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    stats = [media.dir / f"pass-0.log{e}" for e in ("", ".mbtree")]
    try:
        if sound:
            pos = round(first / media.fps * RATE)
            _write_wav(wav, round(seconds * RATE), lambda off, n: media.render(pos + off, n))
        rate, out_h, fps = small_plan(limit, seconds, width, height, media.fps, sound)
        for attempt in range(3):
            frames = max(1, round(seconds * fps))
            head = [media.ffmpeg, "-y", "-v", "error", "-progress", "pipe:1", *_range(media, first, last)]
            video = ["-map", "0:v:0", "-vf", f"trim=end_frame={count},setpts=PTS-STARTPTS,fps={fps},"
                     f"scale=-2:{out_h // 2 * 2}:flags=lanczos," + pixel_filter("libx264"), "-frames:v", str(frames),
                     "-c:v", "libx264", "-preset", "fast", "-b:v", str(rate), "-maxrate", str(int(rate * 1.5)),
                     "-bufsize", str(rate * 2), "-passlogfile", "pass"]
            if not _run([*head, *video, "-pass", "1", "-an", "-f", "null", "-"], media.dir, frames,
                        lambda v: on_progress(v * 0.4), cancelled):
                return None
            cmd = [*head, *(["-i", str(wav)] if sound else []), *video, "-pass", "2"]
            if sound:
                cmd += [*_audio_args([MIX], 1), "-c:a", "aac", "-b:a", "96k"]
            if not _run([*cmd, "-movflags", "+faststart", str(part)], media.dir, frames,
                        lambda v: on_progress(0.4 + v * 0.6), cancelled):
                return None
            size = part.stat().st_size
            if size < limit:
                os.replace(part, dst)
                return dst
            rate = int(rate * limit / size * 0.93)
        raise ClipError("Der Clip ließ sich nicht klein genug machen. Kürze die Auswahl etwas.")
    finally:
        _remove([part, wav, *stats])


def merge_layout(items):
    """Gemeinsame Größe und Bildrate: jeweils der größte Wert aller Clips."""
    w, h = max(((w, h) for _, _, w, h in items), key=lambda s: s[0] * s[1])
    fps = 60 if max(f for _, f, _, _ in items) > 31 else 30
    return w // 2 * 2, h // 2 * 2, fps


def export_merge(paths, folder, ffmpeg, encoder, quality, on_progress, cancelled):
    """Fügt Clips in der angegebenen Reihenfolge zu einem neuen Clip zusammen."""
    parts, wavs, part = [], [], None
    try:
        items = []
        for i, path in enumerate(paths):
            if cancelled():
                return None
            m = Media(path, ffmpeg)
            parts.append(m)
            cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
            items.append((m.seconds, m.fps, int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                          int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))))
            cap.release()
            on_progress(0.15 * (i + 1) / len(paths))
        w, h, fps = merge_layout(items)
        lengths = [max(1, round(s * fps)) for s, _, _, _ in items]
        frames = sum(lengths)
        starts, pos = [], 0                                      # Tonposition jedes Clips, passend zum Bild
        for n in lengths:
            starts.append(round(pos / fps * RATE))
            pos += n
        total = round(frames / fps * RATE)
        ends = [*starts[1:], total]

        def render(name):
            def fn(off, n):
                out = np.zeros((n, 2), np.int16)
                for m, a, b in zip(parts, starts, ends):
                    lo, hi = max(off, a), min(off + n, b)
                    if lo >= hi:
                        continue
                    if name is None:
                        out[lo - off:hi - off] = m.render(lo - a, hi - lo)
                    else:
                        mix = np.zeros((hi - lo, 2), np.int32)
                        for t in m.tracks:
                            if t.name == name and t is not m.mix:
                                data = t.data[lo - a:hi - a]
                                mix[:len(data)] += data
                        out[lo - off:hi - off] = np.clip(mix, -32768, 32767)
                return out
            return fn
        names = []
        if any(m.mix is not None for m in parts):
            singles = {t.name for m in parts for t in m.tracks if t is not m.mix}
            names = [None, *sorted(singles, key=lambda n: (n != "Mikrofon", n == TOTAL, n.lower()))]
        work = parts[0].dir
        for i, name in enumerate(names):
            wav = work / f"export_{i}.wav"
            wavs.append(wav)
            _write_wav(wav, total, render(name))
        dst = Path(folder) / "Zusammengefügt" / f"Zusammengefügt_{datetime.now():%Y-%m-%d_%H-%M-%S}.mp4"
        dst.parent.mkdir(parents=True, exist_ok=True)
        part = dst.with_name(dst.stem + ".part.mp4")
        cmd = [ffmpeg, "-y", "-v", "error", "-progress", "pipe:1"]
        for p in paths:
            cmd += ["-i", str(p)]
        for wav in wavs:
            cmd += ["-i", str(wav)]
        chain = "".join(
            f"[{i}:v:0]fps={fps},tpad=stop_mode=clone:stop=5,trim=end_frame={n},setpts=PTS-STARTPTS,"
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[v{i}];" for i, n in enumerate(lengths))
        chain += "".join(f"[v{i}]" for i in range(len(paths)))
        chain += f"concat=n={len(paths)}:v=1:a=0,{pixel_filter(encoder)}[v]"
        cmd += ["-filter_complex", chain, "-map", "[v]", "-frames:v", str(frames), "-r", str(fps),
                *encoder_args(encoder, quality), *_audio_args([n or MIX for n in names], len(paths))]
        if names:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        if not _run([*cmd, "-movflags", "+faststart", str(part)], work, frames,
                    lambda v: on_progress(0.2 + v * 0.8), cancelled):
            return None
        os.replace(part, dst)
        return dst
    finally:
        _remove([*wavs, *([part] if part else [])])
        for m in parts:
            m.close()
