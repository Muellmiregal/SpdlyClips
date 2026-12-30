# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Bildquelle: fester Bildschirm oder aktives Fenster (Windows Graphics Capture)."""
import threading
import time

import cv2
import numpy as np

from . import games, win

cv2.setNumThreads(2)


def fit_frame(bgra, out_w, out_h):
    """Skaliert ohne Verzerrung auf die Ausgabegröße und liefert I420."""
    h, w = bgra.shape[:2]
    if (w, h) != (out_w, out_h):
        f = min(out_w / w, out_h / h)
        nw, nh = max(2, min(out_w, round(w * f))), max(2, min(out_h, round(h * f)))
        small = cv2.resize(bgra, (nw, nh), interpolation=cv2.INTER_LINEAR)
        if (nw, nh) == (out_w, out_h):
            bgra = small
        else:
            bgra = np.zeros((out_h, out_w, bgra.shape[2]), np.uint8)
            x, y = (out_w - nw) // 2, (out_h - nh) // 2
            bgra[y:y + nh, x:x + nw] = small
    return cv2.cvtColor(np.ascontiguousarray(bgra), cv2.COLOR_BGRA2YUV_I420)


class WgcSource:
    """Aufnahme über die Windows Graphics Capture API."""
    combo = 0                                     # zuletzt funktionierende Optionen

    def __init__(self, target, fps, sink):
        from windows_capture import WindowsCapture
        self.first = threading.Event()
        self.closed = False
        self.ctrl = None
        kind, value = target
        where = {"window_hwnd": value} if kind == "window" else {"monitor_index": value.index}
        interval = max(1, 500 // fps)
        combos = [dict(draw_border=False, minimum_update_interval=interval),
                  dict(draw_border=False), dict(minimum_update_interval=interval), dict()]
        error = None
        for i in range(WgcSource.combo, len(combos)):
            alive = [True]
            try:
                cap = WindowsCapture(cursor_capture=True, **combos[i], **where)

                def on_frame_arrived(frame, control, alive=alive):
                    if not alive[0]:
                        control.stop()
                        return
                    sink(self, frame.frame_buffer)
                    self.first.set()

                def on_closed(alive=alive):
                    if alive[0]:
                        self.closed = True

                cap.event(on_frame_arrived)
                cap.event(on_closed)
                self._alive = alive
                self.ctrl = cap.start_free_threaded()
                end = time.monotonic() + 0.5
                while time.monotonic() < end and not self.first.is_set() and not self.ctrl.is_finished():
                    time.sleep(0.01)
                if self.first.is_set() or not self.ctrl.is_finished():
                    if self.first.is_set():
                        WgcSource.combo = i
                    self.closed = False
                    return
                error = RuntimeError("Aufnahme wurde sofort beendet")
            except Exception as e:
                error = e
            alive[0] = False
            if kind == "window" and not win.window_alive(value):
                break
        raise error or RuntimeError("Aufnahme nicht möglich")

    @property
    def finished(self):
        return self.closed or self.ctrl.is_finished()

    def stop(self):
        self._alive[0] = False
        ctrl = self.ctrl
        threading.Thread(target=lambda: self._quiet(ctrl.stop), daemon=True).start()

    @staticmethod
    def _quiet(fn):
        try:
            fn()
        except Exception:
            pass


class DuplicationSource:
    """Aufnahme über die Desktop-Duplizierung: ohne gelben Rand auf Windows 10, aber ohne Mauszeiger."""

    def __init__(self, target, fps, sink):
        self.target, self.fps, self.sink = target, fps, sink
        self.finished = False
        self.error = None
        self._stop = False
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        if not self._ready.wait(4):
            self.stop()
            raise RuntimeError(self.error or "keine Antwort")

    def _place(self):
        """Bildschirm und Ausschnitt (None = ganzer Bildschirm)."""
        kind, value = self.target
        if kind == "monitor":
            return value, None
        x, y, w, h = win.window_rect(value)
        mons = win.list_monitors()
        cx, cy = x + w // 2, y + h // 2
        mon = next((m for m in mons if m.x <= cx < m.x + m.w and m.y <= cy < m.y + m.h), None)
        return mon, (x, y, w, h)

    def _run(self):
        from windows_capture import DxgiDuplicationSession
        session = index = None
        while not self._stop:
            t = time.perf_counter()
            pause = 0
            try:
                kind, value = self.target
                if kind == "window" and not win.window_alive(value):
                    break
                # Nur wenn das Fenster vorne ist, sonst wären fremde Fenster im Clip
                if kind == "monitor" or win.foreground_window() == value or not self._ready.is_set():
                    mon, box = self._place()
                    if mon is None:
                        raise RuntimeError("Bildschirm nicht gefunden")
                    if session is None or index != mon.index:
                        session = None                    # Windows erlaubt nur eine Sitzung je Bildschirm
                        session, index = DxgiDuplicationSession(mon.index), mon.index
                    frame = session.acquire_frame(0)      # nicht im Baustein warten, sonst stockt der Ton
                    if frame is not None:
                        if (frame.width, frame.height) != (mon.w, mon.h):
                            raise RuntimeError("Bildschirm ist gedreht oder wechselt gerade die Auflösung")
                        img = self._bgra(frame)
                        if box:
                            x, y = max(0, box[0] - mon.x), max(0, box[1] - mon.y)
                            img = img[y:box[1] - mon.y + box[3], x:box[0] - mon.x + box[2]]
                        front = kind == "monitor" or win.foreground_window() == value
                        if front and img.shape[0] > 1 and img.shape[1] > 1 and not self._stop:
                            self.sink(self, img)
                        del img
                    frame = None
                    self._ready.set()
            except Exception as e:  # z. B. Sperrbildschirm oder Wechsel ins Vollbild
                self.error, session, pause = str(e), None, 0.3  # nur Text: der Fehler selbst hielte die Sitzung fest
            time.sleep(max(0.001, pause, 1 / self.fps - (time.perf_counter() - t)))
        frame = session = None
        self.finished = True

    @staticmethod
    def _bgra(frame):
        if frame.color_format == "bgra8":
            return frame.to_numpy()
        if frame.color_format == "rgba8":
            return cv2.cvtColor(frame.to_numpy(), cv2.COLOR_RGBA2BGRA)
        return cv2.cvtColor(np.ascontiguousarray(frame.to_bgr()), cv2.COLOR_BGR2BGRA)

    def stop(self):
        self._stop = True
        if threading.current_thread() is not self._thread:
            self._thread.join(1)                          # erst freigeben, dann darf die nächste Sitzung starten


class GdiSource:
    """Ersatz, falls Windows Graphics Capture nicht verfügbar ist."""

    def __init__(self, target, fps, sink):
        self.target, self.fps, self.sink = target, min(fps, 30), sink
        self.finished = False
        self._stop = False
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        import mss
        kind, value = self.target
        try:
            with mss.mss() as grab:
                while not self._stop:
                    t = time.perf_counter()
                    if kind == "window":
                        if not win.window_alive(value):
                            break
                        # Nur wenn das Fenster vorne ist, sonst wären fremde Fenster im Clip
                        box = win.window_rect(value) if win.foreground_window() == value else None
                    else:
                        box = value[3:7]
                    if box and box[2] > 1 and box[3] > 1:
                        shot = grab.grab({"left": box[0], "top": box[1], "width": box[2], "height": box[3]})
                        if self._stop:
                            break
                        self.sink(self, np.frombuffer(shot.raw, np.uint8).reshape(shot.height, shot.width, 4))
                    time.sleep(max(0.001, 1 / self.fps - (time.perf_counter() - t)))
        except Exception:
            pass
        self.finished = True

    def stop(self):
        self._stop = True


class CaptureManager:
    """Wählt die Bildquelle und hält immer das neueste Bild bereit."""

    def __init__(self, cfg, on_message, on_pause):
        self.cfg = cfg
        self.on_message = on_message
        self.on_pause = on_pause                  # on_pause(True/False)
        self.latest = None
        self.game = None
        self.source = None
        self.target = None
        self.use_gdi = False
        self.hide_border = False
        self._border_fails = 0
        self.paused = False
        self._size = (1920, 1080)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._invalid_since = None
        self._fallback = False
        self._lost_monitor = False
        self._fails = 0
        self._retry_at = 0

    def start(self, width, height):
        self._size = (width, height)
        self.latest = np.concatenate([np.full(width * height, 16, np.uint8),
                                      np.full(width * height // 2, 128, np.uint8)]).reshape(-1, width)
        self.paused = False
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(5)
        self._switch(None)

    def _sink(self, source, bgra):
        if source is not self.source and self.source is not None:
            return
        img = fit_frame(bgra, *self._size)
        with self._lock:
            if self.source is None or source is self.source:
                self.latest = img

    # ---------- Quelle bestimmen ----------
    def _monitor_target(self):
        mons = win.list_monitors()
        wanted = self.cfg["monitor"]
        mon = next((m for m in mons if m.device == wanted), None)
        if mon is None:
            mon = next((m for m in mons if m.primary), mons[0] if mons else None)
            if wanted and not self._lost_monitor and mon:
                self._lost_monitor = True
                self.on_message("Bildschirm fehlt", "Der gewählte Bildschirm ist nicht angeschlossen. "
                                                    "Es wird der Hauptbildschirm aufgenommen.")
        else:
            self._lost_monitor = False
        return ("monitor", mon) if mon else None

    def _decide(self):
        """Liefert (Ziel, pausieren)."""
        if self.cfg["source_mode"] == "monitor":
            return self._monitor_target(), False
        current = self.target if self.target and self.target[0] == "window" \
            and win.window_alive(self.target[1]) else None
        hwnd = win.foreground_window()
        if self.cfg["only_games"]:
            if hwnd and games.game_of(hwnd, self.cfg["game_map"]):
                return ("window", hwnd), False
            if current and games.game_of(current[1], self.cfg["game_map"]):
                return current, False
            return None, True
        if hwnd:
            self._invalid_since, self._fallback = None, False
            return ("window", hwnd), False
        if current:
            self._invalid_since = None
            return current, False
        # Fenster geschlossen und kein neues aktiv: kurz warten, dann Hauptbildschirm
        self._invalid_since = self._invalid_since or time.monotonic()
        if time.monotonic() - self._invalid_since < 1 and not self._fallback:
            return self.target, False
        if not self._fallback:
            self._fallback = True
            self.on_message("Kein Fenster aktiv", "Bis du ein Fenster öffnest, wird der Hauptbildschirm aufgenommen.")
        mon = win.primary_monitor()
        return (("monitor", mon) if mon else None), False

    def _switch(self, target):
        old, new = self.source, None
        self.source = None
        if old:
            old.stop()
        self.target = target
        if target is None:
            return
        if self.hide_border:
            try:
                if self._border_fails >= 2:
                    raise RuntimeError("nicht verfügbar")
                new = DuplicationSource(target, self.cfg["fps"], self._sink)
                self._border_fails = 0
            except Exception as e:
                if target[0] == "window" and not win.window_alive(target[1]):
                    self._retry_at = time.monotonic() + 0.3
                    return
                new = GdiSource(target, self.cfg["fps"], self._sink)
                self._border_fails += 1
                if self._border_fails == 1:
                    self.on_message("Einfache Aufnahme", f"Die schnelle Aufnahme ohne Rand geht hier nicht ({e}). "
                                    "SpdlyClips nutzt die einfache Aufnahme mit höchstens 30 Bildern pro Sekunde.")
        elif not self.use_gdi:
            try:
                new = WgcSource(target, self.cfg["fps"], self._sink)
            except Exception as e:
                if target[0] == "window" and not win.window_alive(target[1]):
                    self._retry_at = time.monotonic() + 0.3
                    return
                self._fails += 1
                if self._fails >= 2 or target[0] == "monitor":
                    self.use_gdi = True
                    self.on_message("Einfache Aufnahme", "Die schnelle Windows-Aufnahme ist nicht verfügbar "
                                    f"({e}). SpdlyClips nutzt die einfache Aufnahme mit höchstens 30 Bildern pro Sekunde.")
        if new is None:
            new = GdiSource(target, self.cfg["fps"], self._sink) if self.use_gdi else None
            if new is None:
                self._retry_at = time.monotonic() + 1
        else:
            self._fails = 0
        with self._lock:
            self.source = new

    def _loop(self):
        while not self._stop.is_set():
            try:
                target, pause = self._decide()
                if pause != self.paused:
                    self.paused = pause
                    self.on_pause(pause)
                gone = target and target[0] == "window" and not win.window_alive(target[1])
                dead = not gone and (self.source is None or self.source.finished)
                if self.hide_border != self.cfg["hide_border"]:
                    self.hide_border = self.cfg["hide_border"]
                    self._border_fails = 0
                    self._switch(None)
                    self._retry_at = 0
                if target != self.target or (target and dead and time.monotonic() > self._retry_at):
                    if dead and target == self.target:
                        self._retry_at = time.monotonic() + 1
                    self._switch(target)
            except Exception as e:
                self.on_message("Bildaufnahme", f"Fehler bei der Bildaufnahme: {e}")
                self._stop.wait(5)
            self._stop.wait(0.2)

    def describe(self):
        """Was gerade aufgenommen wird, als Text für die Vorschau."""
        target = self.target
        if self.paused or target is None:
            return ""
        kind, value = target
        if kind == "monitor":
            return f"Bildschirm {value.index}: {value.name} ({value.w} × {value.h})"
        title = win.window_title(value) if win.window_alive(value) else ""
        return f"Fenster: {title or 'ohne Titel'}"

    def preview(self, max_w, max_h):
        """Aktuelles Bild verkleinert als RGB, so wie es im Clip landet."""
        img = self.latest
        if img is None:
            return None
        w, h = self._size
        f = min(max_w / w, max_h / h, 1)
        nw, nh = max(2, int(w * f) // 2 * 2), max(2, int(h * f) // 2 * 2)
        rgb = cv2.cvtColor(img, cv2.COLOR_YUV2RGB_I420)
        return cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA) if f < 1 else rgb
