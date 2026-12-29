# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Encoding mit FFmpeg, Segmentpuffer und Speichern der Clips."""
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .timeline import Clock

QUALITY = {"Niedrig": 30, "Mittel": 26, "Hoch": 22, "Sehr hoch": 18}
LABELS = {"h264_nvenc": "NVIDIA (NVENC)", "h264_amf": "AMD (AMF)", "h264_qsv": "Intel (Quick Sync)",
          "libx264": "Prozessor (x264)"}
EXACT_LIMIT = 15             # bis zu dieser Länge wird bildgenau geschnitten
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
LOW_PRIO = 0x00004000 if sys.platform == "win32" else 0


def find_ffmpeg():
    name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    base = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    for p in (base / name, base.parent / name):
        if p.is_file():
            return str(p)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def encoder_args(enc, q):
    q = str(q)
    return {
        "h264_nvenc": ["-c:v", enc, "-preset", "p4", "-rc", "vbr", "-cq", q, "-b:v", "0", "-bf", "0",
                       "-forced-idr", "1", "-delay", "0"],
        "h264_amf": ["-c:v", enc, "-quality", "balanced", "-rc", "cqp", "-qp_i", q, "-qp_p", q, "-bf", "0",
                     "-forced_idr", "1"],
        "h264_qsv": ["-c:v", enc, "-preset", "veryfast", "-global_quality", q, "-bf", "0", "-forced_idr", "1",
                     "-async_depth", "2"],
        "libx264": ["-c:v", enc, "-preset", "veryfast", "-tune", "zerolatency", "-crf", q, "-bf", "0"],
    }[enc]


def pixel_filter(enc):
    fmt = "nv12" if enc in ("h264_amf", "h264_qsv") else "yuv420p"
    return f"setparams=range=tv:colorspace=smpte170m:color_primaries=bt709:color_trc=bt709,format={fmt}"


def probe_encoder(ffmpeg, enc):
    """Probiert den Encoder wirklich aus, statt nur nach ihm zu fragen."""
    cmd = [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=s=1280x720:r=30:d=0.5", "-vf", pixel_filter(enc),
           *encoder_args(enc, 24), "-f", "null", "-"]
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=20,
                              creationflags=NO_WINDOW).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def mark_args(marks):
    """Marken stehen als Kommentar in der MP4 und überstehen so auch das Umbenennen."""
    return ["-metadata", "comment=SpdlyClips-Marken:" + ";".join(f"{m:.3f}" for m in marks)] if marks else []


class ClipError(Exception):
    pass


class Session:
    """Eine laufende Aufnahme: ein FFmpeg-Prozess und seine Segmente."""

    def __init__(self, ffmpeg, enc, folder, w, h, fps, quality, get_frame, keep_seconds, on_fail):
        self.ffmpeg, self.enc, self.dir = ffmpeg, enc, Path(folder)
        self.fps, self.sf, self.q = fps, fps // 2, QUALITY[quality]     # Segment = 0,5 s
        self.get_frame, self.keep_seconds, self.on_fail = get_frame, keep_seconds, on_fail
        self.oldest = 0
        self.failed = False
        self._pins = []
        self.marks = []                                  # markierte Momente in Aufnahmezeit
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.dir.mkdir(parents=True, exist_ok=True)
        self._log = open(self.dir / "ffmpeg.log", "wb")
        self.proc = subprocess.Popen(
            [ffmpeg, "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-r", str(fps),
             "-i", "-", "-an", "-vf", pixel_filter(enc), *encoder_args(enc, self.q),
             "-g", str(self.sf), "-force_key_frames", f"expr:eq(mod(n,{self.sf}),0)",
             "-f", "segment", "-segment_time", "0.5", "-segment_time_delta", f"{0.5 / fps:.5f}",
             "-segment_format", "mpegts", str(self.dir / "%09d.ts")],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self._log, creationflags=NO_WINDOW, bufsize=0)
        self.clock = Clock()
        self._thread = threading.Thread(target=self._pace, daemon=True)
        self._thread.start()

    def seg(self, i):
        return self.dir / f"{i:09d}.ts"

    def _pace(self):
        """Schickt mit konstanter Bildrate immer das neueste Bild an FFmpeg."""
        n = 0
        reason = None
        try:
            while not self._stop.is_set():
                due = int(self.clock.now() * self.fps)
                if n > due or self.clock.paused:
                    self._stop.wait(0.05) if self.clock.paused else \
                        time.sleep(max(0.0005, n / self.fps - self.clock.now()))
                    continue
                if due - n > 3 * self.fps:
                    reason = "slow"
                    break
                data = memoryview(self.get_frame()).cast("B")
                while data:                              # Pipe kann Teilmengen annehmen
                    data = data[self.proc.stdin.write(data):]
                n += 1
                if n % self.fps == 0:
                    self._cleanup(n)
        except (OSError, ValueError):
            reason = "encoder"
        if reason and not self._stop.is_set():
            self.failed = True
            self.on_fail(self, reason)

    def _cleanup(self, frame):
        limit = frame // self.sf - 2 * (self.keep_seconds() + 12)
        with self._lock:
            limit = min([limit, *self._pins])
        while self.oldest < limit:
            try:
                self.seg(self.oldest).unlink(missing_ok=True)
            except OSError:
                break
            self.oldest += 1

    def log_tail(self):
        try:
            return (self.dir / "ffmpeg.log").read_text("utf-8", "ignore").strip()[-300:]
        except OSError:
            return ""

    def save(self, seconds, out_path, export_tracks, at=None, keep_wavs=False):
        """Speichert die letzten `seconds` Sekunden vor Aufnahmezeit `at`."""
        at = self.clock.now() if at is None else at
        end = int(at * self.fps)
        want = round(seconds * self.fps)
        first = max(self.oldest, max(0, end - want) // self.sf)
        with self._lock:
            self._pins.append(first)
        tmp = []
        try:
            last = (max(end, 1) - 1) // self.sf
            deadline = time.monotonic() + 10
            idle = None
            while not self.seg(last + 1).exists():       # letztes Segment muss fertig geschrieben sein
                if self.clock.paused or self.failed or self._stop.is_set():
                    idle = idle or time.monotonic()
                    if time.monotonic() - idle > 0.7:
                        break
                if time.monotonic() > deadline:
                    raise ClipError("Der Encoder antwortet nicht. " + self.log_tail())
                time.sleep(0.03)
            if not self.seg(last + 1).exists():          # pausiert: nur fertige Segmente verwenden
                while last >= first and not self.seg(last + 1).exists():
                    last -= 1
                end = min(end, (last + 1) * self.sf)
            if last < first or end <= 0:
                raise ClipError("Es ist noch nichts aufgenommen. Versuche es in ein paar Sekunden noch einmal.")
            time.sleep(0.35)                             # Vorlauf der Sprachaktivierung abwarten
            exact = seconds <= EXACT_LIMIT
            start = max(end - want, first * self.sf) if exact else first * self.sf
            frames = end - start
            stamp = f"clip_{time.time_ns()}"
            joined = self.dir / f"{stamp}.join"
            tmp.append(joined)
            with open(joined, "wb") as f:
                for i in range(first, last + 1):
                    with open(self.seg(i), "rb") as part:
                        shutil.copyfileobj(part, f, 1 << 20)
            cmd = [self.ffmpeg, "-y", "-v", "error", "-f", "mpegts", "-i", str(joined)]
            tracks = export_tracks(self.dir, stamp, start / self.fps, frames / self.fps)
            tmp += [wav for _, wav in tracks]
            for _, wav in tracks:
                cmd += ["-i", str(wav)]
            cmd += ["-map", "0:v"]
            marks = [m - start / self.fps for m in list(self.marks) if start <= m * self.fps < end]
            cmd += mark_args(marks)
            for i, (name, _) in enumerate(tracks):
                cmd += ["-map", f"{i + 1}:a", f"-metadata:s:a:{i}", f"title={name}",
                        f"-metadata:s:a:{i}", f"handler_name={name}",
                        f"-disposition:a:{i}", "default" if i == 0 else "0"]
            if tracks:
                cmd += ["-c:a", "aac", "-b:a", "192k"]
            if exact:
                a = start - first * self.sf
                cmd += ["-vf", f"trim=start_frame={a}:end_frame={a + frames},setpts=PTS-STARTPTS,"
                        + pixel_filter(self.enc), "-r", str(self.fps), *encoder_args(self.enc, max(self.q - 2, 14))]
            else:
                cmd += ["-c:v", "copy", "-frames:v", str(frames)]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            part = out_path.with_name(out_path.stem + ".part.mp4")
            tmp.append(part)
            cmd += ["-movflags", "+faststart", str(part)]
            r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, creationflags=NO_WINDOW | LOW_PRIO)
            if r.returncode or not part.exists():
                raise ClipError("FFmpeg-Fehler: " + r.stderr.decode("utf-8", "ignore").strip()[-300:])
            os.replace(part, out_path)
            if keep_wavs and len(tracks) > 1:
                folder = out_path.with_name(out_path.stem + "_Tonspuren")
                folder.mkdir(exist_ok=True)
                for i, (name, wav) in enumerate(tracks, 1):
                    shutil.move(str(wav), str(folder / f"{i}_{name}.wav"))
            return out_path, frames / self.fps
        finally:
            with self._lock:
                self._pins.remove(first)
            for p in tmp:
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass

    def stop(self):
        self._stop.set()
        self._thread.join(2)
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(4)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self._thread.join(2)
        self._log.close()

    def discard(self):
        for _ in range(50):                              # laufendes Speichern abwarten
            with self._lock:
                if not self._pins:
                    break
            time.sleep(0.2)
        shutil.rmtree(self.dir, ignore_errors=True)
