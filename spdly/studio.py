# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Galerie und Schnittfenster."""
import os
import subprocess
import sys
import threading
from collections import OrderedDict
from datetime import date

from PySide6.QtCore import QFile, QMimeData, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QFileDialog, QInputDialog, QLabel, QLineEdit, QMenu,
                               QApplication, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import effects as fx
from . import games, media
from .recorder import LABELS, QUALITY, ClipError, find_ffmpeg, probe_encoder

GOLD, BG, PANEL, LINE, TEXT, DIM = "#F5C22B", "#0D0C08", "#17150E", "#3A3420", "#F4F0E2", "#B5AD94"


def to_image(rgb):
    h, w = rgb.shape[:2]
    return QImage(rgb.tobytes(), w, h, w * 3, QImage.Format.Format_RGB888).copy()


def clock(t, digits=0):
    if digits:
        whole = int(t * 10 ** digits + 1e-6)
        return f"{whole // 10 ** digits // 60}:{whole // 10 ** digits % 60:02d},{whole % 10 ** digits:0{digits}d}"
    return f"{int(t + 0.5) // 60}:{int(t + 0.5) % 60:02d}"


# ---------- Galerie ----------
class DayGrid(QWidget):
    """Alle Clips eines Tages als Kacheln."""
    opened = Signal(object)
    menu = Signal(object, object)
    GAP, TEXT_H, MIN_W = 14, 44, 210

    def __init__(self, clips, thumbs, wanted, picked):
        super().__init__()
        self.picked = picked                                      # Pfade in Reihenfolge oder None
        self.clips, self.thumbs, self.wanted = clips, thumbs, wanted
        self.hover = self.focus = -1
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def _cols(self, w):
        return max(1, (w + self.GAP) // (self.MIN_W + self.GAP))

    def _cell(self, w):
        cols = self._cols(w)
        cw = (w - self.GAP * (cols - 1)) // cols
        return cols, cw, cw * 9 // 16 + self.TEXT_H

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        cols, _, ch = self._cell(w)
        rows = (len(self.clips) + cols - 1) // cols
        return rows * ch + (rows - 1) * self.GAP

    def sizeHint(self):
        return QSize(600, self.heightForWidth(max(self.width(), 200)))

    def rect_of(self, i):
        cols, cw, ch = self._cell(self.width())
        return QRect(i % cols * (cw + self.GAP), i // cols * (ch + self.GAP), cw, ch)

    def index_at(self, pos):
        return next((i for i in range(len(self.clips)) if self.rect_of(i).contains(pos)), -1)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        small = QFont(self.font())
        small.setPointSizeF(max(7.5, small.pointSizeF() - 1.5))
        for i, clip in enumerate(self.clips):
            r = self.rect_of(i)
            if not r.intersects(e.rect()):
                continue
            pic = QRect(r.x(), r.y(), r.width(), r.width() * 9 // 16)
            path = QPainterPath()
            path.addRoundedRect(QRectF(pic), 8, 8)
            p.save()
            p.setClipPath(path)
            p.fillRect(pic, QColor("#241F10"))
            pix, seconds = self.thumbs.get(clip.path, (None, None))
            if pix is not None:
                p.drawPixmap(pic, pix)
            elif seconds is None:
                self.wanted(clip)
            p.restore()
            if seconds:
                p.setFont(small)
                text = clock(max(seconds, 1))
                tw = p.fontMetrics().horizontalAdvance(text) + 12
                box = QRectF(pic.right() - tw - 6, pic.bottom() - 25, tw, 19)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 190))
                p.drawRoundedRect(box, 4, 4)
                p.setPen(QColor(TEXT))
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
            if i == self.hover or (i == self.focus and self.hasFocus()):
                p.setPen(QPen(QColor(GOLD), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(pic).adjusted(1, 1, -1, -1), 8, 8)
            if self.picked() is not None:
                order = self.picked()
                dot = QRectF(pic.x() + 8, pic.y() + 8, 26, 26)
                chosen = clip.path in order
                if chosen:
                    p.setPen(QPen(QColor(GOLD), 3))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(QRectF(pic).adjusted(1.5, 1.5, -1.5, -1.5), 8, 8)
                p.setPen(QPen(QColor(GOLD if chosen else TEXT), 2))
                p.setBrush(QColor(GOLD) if chosen else QColor(0, 0, 0, 150))
                p.drawEllipse(dot)
                if chosen:
                    p.setPen(QColor("#14110A"))
                    p.setFont(self.font())
                    p.drawText(dot, Qt.AlignmentFlag.AlignCenter, str(order.index(clip.path) + 1))
            p.setFont(self.font())
            p.setPen(QColor(TEXT))
            title = clip.game + (" (Schnitt)" if "_Schnitt" in clip.path.stem else
                                 " (Discord)" if "_Discord" in clip.path.stem else "")
            line = QRect(r.x() + 2, pic.bottom() + 5, r.width() - 4, 19)
            p.drawText(line, Qt.AlignmentFlag.AlignVCenter,
                       p.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, line.width()))
            p.setFont(small)
            p.setPen(QColor(DIM))
            p.drawText(line.translated(0, 18), Qt.AlignmentFlag.AlignVCenter,
                       f"{clip.when:%H:%M} Uhr · {clip.size / 1e6:.0f} MB".replace(" 0 MB", " unter 1 MB"))

    def mouseMoveEvent(self, e):
        i = self.index_at(e.position().toPoint())
        if i != self.hover:
            self.hover = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0 else Qt.CursorShape.ArrowCursor)
            self.setToolTip(self.clips[i].path.name if i >= 0 else "")
            self.update()

    def leaveEvent(self, _):
        self.hover = -1
        self.update()

    def mouseReleaseEvent(self, e):
        i = self.index_at(e.position().toPoint())
        if i >= 0 and e.button() == Qt.MouseButton.LeftButton:
            self.opened.emit(self.clips[i])

    def contextMenuEvent(self, e):
        i = self.index_at(e.pos()) if e.reason() == e.Reason.Mouse else self.focus
        if 0 <= i < len(self.clips):
            self.menu.emit(self.clips[i], e.globalPos())

    def focusInEvent(self, e):
        self.focus = max(self.focus, 0)
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self.update()
        super().focusOutEvent(e)

    def keyPressEvent(self, e):
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -self._cols(self.width()),
                Qt.Key.Key_Down: self._cols(self.width())}.get(e.key())
        if step and 0 <= self.focus + step < len(self.clips):
            self.focus += step
            self.update()
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.focus >= 0:
            self.opened.emit(self.clips[self.focus])
        else:
            super().keyPressEvent(e)


class Gallery(QWidget):
    opened = Signal(object)
    scanned = Signal(object)
    thumb_ready = Signal(object, object, float)
    progress = Signal(float)
    merged = Signal(object, object)

    def __init__(self, app):
        super().__init__()
        self.a, self.cfg = app, app.cfg
        self.clips, self.thumbs, self.grids = [], {}, []
        self.picked, self.merging, self.cancel = None, False, False
        self._queue, self._cond, self._busy, self._again = OrderedDict(), threading.Condition(), False, False
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 20, 24, 0)
        col.setSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(10)
        title = QLabel("Clips")
        title.setObjectName("title")
        self.count = QLabel()
        self.count.setObjectName("dim")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Clips suchen")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(200)
        self.search.textChanged.connect(self.rebuild)
        self.filter = QComboBox()
        self.filter.setMinimumWidth(150)
        self.filter.activated.connect(self.rebuild)
        self.order = QComboBox()
        self.order.addItems(["Neueste zuerst", "Älteste zuerst"])
        self.order.activated.connect(self.rebuild)
        row.addWidget(title)
        row.addWidget(self.count)
        row.addStretch(1)
        self.pick_button = QPushButton("Zusammenfügen")
        self.pick_button.clicked.connect(lambda: self.set_picking(self.picked is None))
        for w in (self.search, self.filter, self.order, self.pick_button):
            row.addWidget(w)
        col.addLayout(row)
        self.pick_bar = QWidget()
        row = QHBoxLayout(self.pick_bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.pick_text = QLabel()
        self.merge_bar = QProgressBar()
        self.merge_bar.setRange(0, 1000)
        self.merge_bar.setTextVisible(False)
        self.merge_go = QPushButton("Zusammenfügen")
        self.merge_go.setObjectName("primary")
        self.merge_go.clicked.connect(self.merge)
        self.merge_stop = QPushButton("Abbrechen")
        self.merge_stop.clicked.connect(self._stop_picking)
        row.addWidget(self.pick_text)
        row.addWidget(self.merge_bar, 1)
        row.addStretch(1)
        row.addWidget(self.merge_stop)
        row.addWidget(self.merge_go)
        self.pick_bar.hide()
        self.merge_bar.hide()
        col.addWidget(self.pick_bar)
        self.progress.connect(lambda v: self.merge_bar.setValue(int(v * 1000)))
        self.merged.connect(self._merged)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }")
        col.addWidget(self.area, 1)
        self.scanned.connect(self._scanned)
        self.thumb_ready.connect(self._thumb)
        threading.Thread(target=self._thumb_loop, daemon=True).start()

    def refresh(self):
        if self._busy:
            self._again = True
            return
        self._busy = True
        folder = self.cfg["output_dir"]

        def work():
            try:
                clips = media.scan(folder)
            except OSError:
                clips = []
            self.scanned.emit(clips)
        threading.Thread(target=work, daemon=True).start()

    def _scanned(self, clips):
        self._busy = False
        if self._again:
            self._again = False
            self.refresh()
        if clips == self.clips and self.grids:
            return
        self.clips = clips
        current = self.filter.currentData()
        self.filter.clear()
        self.filter.addItem("Alle Spiele", None)
        for game in sorted({c.game for c in clips}, key=lambda g: (g == games.OTHER, g.lower())):
            self.filter.addItem(game, game)
        self.filter.setCurrentIndex(max(0, self.filter.findData(current)))
        self.rebuild()

    def rebuild(self, *_):
        game, words = self.filter.currentData(), self.search.text().lower().split()
        shown = [c for c in self.clips if (not game or c.game == game)
                 and all(w in f"{c.game} {c.path.stem} {c.when:%d.%m.%Y}".lower() for w in words)]
        if self.order.currentIndex() == 1:
            shown.reverse()
        self.count.setText(f"{len(shown)} Clip" + ("" if len(shown) == 1 else "s") if self.clips else "")
        scroll = self.area.verticalScrollBar().value()
        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 12, 20)
        col.setSpacing(10)
        self.grids = []
        days = OrderedDict()
        for c in shown:
            days.setdefault(c.when.date(), []).append(c)
        for day, clips in days.items():
            head = QLabel(media.day_title(day, date.today()))
            head.setObjectName("head")
            grid = DayGrid(clips, self.thumbs, self.want, lambda: self.picked)
            grid.opened.connect(self._clicked)
            grid.menu.connect(self._menu)
            col.addWidget(head)
            col.addWidget(grid)
            col.addSpacing(8)
            self.grids.append(grid)
        if not shown:
            hint = QLabel("Keine Clips gefunden." if self.clips else
                          f"Noch keine Clips. Drücke {self.cfg['hotkey']['name']}, um den ersten zu speichern.")
            hint.setObjectName("dim")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addSpacing(120)
            col.addWidget(hint)
        col.addStretch(1)
        self.area.setWidget(body)
        QTimer.singleShot(0, lambda: self.area.verticalScrollBar().setValue(scroll))

    # ---------- Zusammenfügen ----------
    def set_picking(self, on):
        if self.merging:
            return
        self.picked = [] if on else None
        self.pick_bar.setVisible(on)
        self.pick_button.setVisible(not on)
        self._picked_changed()

    def _stop_picking(self):
        if self.merging:
            self.cancel = True
        else:
            self.set_picking(False)

    def _picked_changed(self):
        n = len(self.picked or [])
        self.pick_text.setText("Klicke die Clips in der gewünschten Reihenfolge an." if n == 0 else
                               f"{n} Clip{'s' if n > 1 else ''} ausgewählt")
        self.merge_go.setEnabled(2 <= n <= 30 and not self.merging)
        for g in self.grids:
            g.update()

    def _clicked(self, clip):
        if self.picked is None:
            self.opened.emit(clip)
        elif not self.merging:
            if clip.path in self.picked:
                self.picked.remove(clip.path)
            else:
                self.picked.append(clip.path)
            self._picked_changed()

    def merge(self):
        paths, folder = list(self.picked), self.cfg["output_dir"]
        self.merging, self.cancel = True, False
        self.merge_bar.setValue(0)
        self.merge_bar.show()
        self.merge_go.setEnabled(False)
        self.pick_text.setText(f"{len(paths)} Clips werden zusammengefügt")
        quality = max(QUALITY[self.cfg["quality"]] - 2, 14)

        def work():
            try:
                ffmpeg = find_ffmpeg()
                if not ffmpeg:
                    raise ClipError("FFmpeg fehlt. Installiere SpdlyClips noch einmal.")
                self.merged.emit(encode_with_fallback(
                    self.a, ffmpeg, lambda enc: media.export_merge(paths, folder, ffmpeg, enc, quality,
                                                                   self.progress.emit, lambda: self.cancel)), None)
            except Exception as e:
                self.merged.emit(None, e)
        threading.Thread(target=work, daemon=True).start()

    def _merged(self, path, error):
        self.merging = False
        self.merge_bar.hide()
        if error:
            self.a.show_message("Zusammenfügen", f"Das hat nicht geklappt: {error}")
        self._picked_changed()
        if path:
            self.set_picking(False)
            self.refresh()

    # Vorschaubilder entstehen erst, wenn sie zu sehen sind
    def want(self, clip):
        with self._cond:
            if clip.path not in self._queue:
                self._queue[clip.path] = clip
                self._cond.notify()

    def _thumb_loop(self):
        while True:
            with self._cond:
                while not self._queue:
                    self._cond.wait()
                clip = next(iter(self._queue.values()))
            try:
                jpg, seconds = media.thumbnail(clip)
                img = QImage(str(jpg)) if jpg else None
            except Exception:
                img, seconds = None, 0
            self.thumb_ready.emit(clip.path, img, seconds)
            with self._cond:
                self._queue.pop(clip.path, None)

    def _thumb(self, path, img, seconds):
        self.thumbs[path] = (QPixmap.fromImage(img) if img is not None and not img.isNull() else None, seconds)
        for g in self.grids:
            g.update()

    def _menu(self, clip, pos):
        m = QMenu(self)
        m.addAction("Ansehen und schneiden", lambda: self.opened.emit(clip))
        m.addAction("Im Ordner zeigen", lambda: self.show_file(clip.path))
        m.addAction("Umbenennen", lambda: self.rename(clip))
        m.addSeparator()
        m.addAction("In den Papierkorb", lambda: self.delete(clip))
        m.exec(pos)

    def show_file(self, path):
        if sys.platform == "win32":
            subprocess.Popen(f'explorer /select,"{path}"')

    def rename(self, clip):
        name, ok = QInputDialog.getText(self, "Clip umbenennen", "Neuer Name:", text=clip.path.stem)
        name = games.safe_name(name) if ok else ""
        if not name or name == clip.path.stem:
            return
        new = clip.path.with_name(name + ".mp4")
        if new.exists():
            self.a.show_message("Umbenennen", "Diesen Namen gibt es schon.")
            return
        try:
            stat = clip.path.stat()
            os.rename(clip.path, new)
            # Datum steht sonst nur im alten Namen
            os.utime(new, (stat.st_atime, clip.when.timestamp()))
            sounds = media.sound_folder(clip.path)
            if sounds.is_dir() and not media.sound_folder(new).exists():
                sounds.rename(media.sound_folder(new))
        except OSError as e:
            self.a.show_message("Umbenennen", f"Das hat nicht geklappt: {e}")
        self.refresh()

    def delete(self, clip):
        box = QMessageBox(self)
        box.setWindowTitle("Clip löschen")
        sounds = media.sound_folder(clip.path)
        box.setText(f"„{clip.path.name}“ in den Papierkorb verschieben?")
        if sounds.is_dir():
            box.setInformativeText("Die WAV-Dateien dieses Clips kommen mit in den Papierkorb.")
        yes = box.addButton("In den Papierkorb", QMessageBox.ButtonRole.DestructiveRole)
        no = box.addButton("Abbrechen", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(no)
        box.exec()
        if box.clickedButton() is not yes:
            return False
        result = QFile.moveToTrash(str(clip.path))
        if not (result[0] if isinstance(result, tuple) else result):
            self.a.show_message("Clip löschen", "Der Clip konnte nicht in den Papierkorb verschoben werden.")
            return False
        if sounds.is_dir():
            QFile.moveToTrash(str(sounds))
        self.refresh()
        return True


def encode_with_fallback(app, ffmpeg, export):
    """Nimmt den Grafikkarten-Encoder und weicht bei Fehlern auf den Prozessor aus."""
    enc = app.core.encoder or next((e for e in LABELS if probe_encoder(ffmpeg, e)), "libx264")
    try:
        return export(enc)
    except ClipError:
        if enc == "libx264":
            raise
        return export("libx264")


# ---------- Schnittfenster ----------
class Screen(QWidget):
    """Zeigt ein Bild mittig und ohne Verzerrung."""
    clicked = Signal()
    picked = Signal(float, float)

    def __init__(self, text=""):
        super().__init__()
        self.image, self.text, self.picking = None, text, False
        self.setMinimumSize(320, 180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_image(self, image):
        self.image = image
        self.update()

    def set_picking(self, on):
        self.picking = on
        self.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if not self.picking or self.image is None:
            self.clicked.emit()
            return
        size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        x = (e.position().x() - (self.width() - size.width()) / 2) / size.width()
        y = (e.position().y() - (self.height() - size.height()) / 2) / size.height()
        self.set_picking(False)
        self.picked.emit(min(max(x, 0), 1), min(max(y, 0), 1))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 8, 8)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#000000"))
        if self.image is not None:
            size = self.image.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            p.drawImage(QRect((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                              size.width(), size.height()), self.image)
        if self.text:
            if self.image is not None:
                p.fillRect(self.rect(), QColor(0, 0, 0, 170))
            p.setPen(QColor(TEXT))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.text)


class Timeline(QWidget):
    """Filmstreifen mit Anfang, Ende und Abspielposition."""
    seek = Signal(float)
    trimmed = Signal()
    EDGE = 12

    def __init__(self):
        super().__init__()
        self.setFixedHeight(64)
        self.setMouseTracking(True)
        self.total, self.start, self.end, self.pos, self.min_len = 1.0, 0.0, 1.0, 0.0, 0.05
        self.strip, self._drag, self.marks = [], None, []

    def x(self, t):
        return self.EDGE + t / self.total * (self.width() - 2 * self.EDGE)

    def t(self, x):
        return min(max((x - self.EDGE) / max(1, self.width() - 2 * self.EDGE), 0), 1) * self.total

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        area = QRectF(self.EDGE, 6, self.width() - 2 * self.EDGE, self.height() - 12)
        p.fillRect(area, QColor("#241F10"))
        if self.strip:
            w = area.width() / len(self.strip)
            for i, img in enumerate(self.strip):
                cell = QRectF(area.x() + i * w, area.y(), w, area.height())
                sw = min(img.width(), img.height() * w / area.height())
                p.drawImage(cell, img, QRectF((img.width() - sw) / 2, 0, sw, img.height()))
        a, b = self.x(self.start), self.x(self.end)
        shade = QColor(8, 7, 4, 200)
        p.fillRect(QRectF(area.x(), area.y(), a - area.x(), area.height()), shade)
        p.fillRect(QRectF(b, area.y(), area.right() - b, area.height()), shade)
        p.setPen(QPen(QColor(GOLD), 2))
        p.drawLine(QPointF(a, 7), QPointF(b, 7))
        p.drawLine(QPointF(a, self.height() - 7), QPointF(b, self.height() - 7))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(GOLD))
        for x in (a - 10, b):
            p.drawRoundedRect(QRectF(x, 6, 10, self.height() - 12), 3, 3)
        p.setPen(QPen(QColor("#14110A"), 2))
        for x in (a - 5, b + 5):
            p.drawLine(QPointF(x, self.height() / 2 - 7), QPointF(x, self.height() / 2 + 7))
        for m in self.marks:
            x = self.x(m)
            p.setPen(QPen(QColor("#14110A"), 1))
            p.setBrush(QColor("#FF7A59"))
            p.drawPolygon(QPolygonF([QPointF(x, self.height() - 20), QPointF(x + 7, self.height() - 11),
                                     QPointF(x, self.height() - 2), QPointF(x - 7, self.height() - 11)]))
        x = self.x(self.pos)
        p.setPen(QPen(QColor("#FFFFFF"), 2))
        p.drawLine(QPointF(x, 2), QPointF(x, self.height() - 2))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPolygon(QPolygonF([QPointF(x - 5, 0), QPointF(x + 5, 0), QPointF(x, 7)]))

    def _grip(self, x):
        da, db = abs(x - (self.x(self.start) - 5)), abs(x - (self.x(self.end) + 5))
        if min(da, db) <= 10:
            return "start" if da <= db else "end"
        return None

    def mousePressEvent(self, e):
        self._drag = self._grip(e.position().x()) or "pos"
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        x = e.position().x()
        if self._drag is None:
            self.setCursor(Qt.CursorShape.SizeHorCursor if self._grip(x) else Qt.CursorShape.PointingHandCursor)
            return
        t = self.t(x + (5 if self._drag == "start" else -5 if self._drag == "end" else 0))
        if self._drag == "start":
            self.start = min(t, self.end - self.min_len)
            t = self.start
        elif self._drag == "end":
            self.end = max(t, self.start + self.min_len)
            t = self.end - self.min_len / 2
        if self._drag != "pos":
            self.trimmed.emit()
        self.seek.emit(t)
        self.update()

    def mouseReleaseEvent(self, _):
        self._drag = None


class Wave(QWidget):
    """Wellenform einer Tonspur."""

    def __init__(self, track, line):
        super().__init__()
        self.track, self.line = track, line
        self.active = True
        self.setMinimumWidth(120)
        self.setFixedHeight(28)

    def paintEvent(self, _):
        p = QPainter(self)
        w, h, line = self.width(), self.height(), self.line
        p.fillRect(self.rect(), QColor(BG))
        peaks, vol = self.track.peaks, self.track.volume / 100
        on, off = QColor(GOLD if self.active else "#5A533E"), QColor("#4A432E")
        n = len(peaks)
        for x in range(0, w, 2):
            t = x / w * line.total
            i, k = int(x / w * n), max(int((x + 2) / w * n), int(x / w * n) + 1)
            v = min(1.0, float(peaks[i:k].max(initial=0)) * vol) ** 0.6 if n else 0
            bar = max(1, v * (h - 4))
            p.fillRect(QRectF(x, (h - bar) / 2, 1.4, bar), on if line.start <= t <= line.end else off)
        p.fillRect(QRectF(line.pos / line.total * w, 0, 1.5, h), QColor("#FFFFFF"))


class Lane(QWidget):
    """Zeitraum eines Effekts, zum Verschieben und Ziehen an den Rändern."""
    changed = Signal()

    def __init__(self, effect, line):
        super().__init__()
        self.effect, self.line, self._drag = effect, line, None
        self.setMinimumWidth(140)
        self.setFixedHeight(28)
        self.setMouseTracking(True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, line, e = self.width(), self.height(), self.line, self.effect
        p.fillRect(self.rect(), QColor(BG))
        a, b = e.start / line.total * w, e.end / line.total * w
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fx.lane_color(e.kind)))
        p.drawRoundedRect(QRectF(a, 4, max(3, b - a), h - 8), 4, 4)
        p.fillRect(QRectF(line.pos / line.total * w, 0, 1.5, h), QColor("#FFFFFF"))

    def _part(self, x):
        a, b = (v / self.line.total * self.width() for v in (self.effect.start, self.effect.end))
        edge = min(8, max(3, (b - a) / 4))
        return "start" if abs(x - a) <= edge else "end" if abs(x - b) <= edge else "move" if a < x < b else None

    def mousePressEvent(self, e):
        x = e.position().x()
        part = self._part(x)
        if part:
            self._drag = (part, x / self.width() * self.line.total, self.effect.start, self.effect.end)

    def mouseMoveEvent(self, e):
        x = e.position().x()
        if not self._drag:
            part = self._part(x)
            self.setCursor(Qt.CursorShape.SizeHorCursor if part in ("start", "end") else
                           Qt.CursorShape.OpenHandCursor if part else Qt.CursorShape.ArrowCursor)
            return
        part, origin, start, end = self._drag
        delta, total, fxe = x / self.width() * self.line.total - origin, self.line.total, self.effect
        if part == "start":
            fxe.start = min(max(start + delta, 0), end - 0.1)
        elif part == "end":
            fxe.end = max(min(end + delta, total), start + 0.1)
        else:
            delta = min(max(delta, -start), total - end)
            fxe.start, fxe.end = start + delta, end + delta
        self.changed.emit()
        self.update()

    def mouseReleaseEvent(self, _):
        self._drag = None


class Editor(QWidget):
    closed = Signal()
    loaded = Signal(object, object)
    strip_ready = Signal(object, object)
    frame_ready = Signal(object, int, object)
    progress = Signal(float)
    exported = Signal(object, object, str)
    music_ready = Signal(object, object, object)

    def __init__(self, app):
        super().__init__()
        self.a, self.cfg = app, app.cfg
        self.clip = self.media = self.player = self.reader = None
        self.token = None
        self.exporting = self.cancel = False
        self._shown = -1
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 16, 24, 16)
        col.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(10)
        back = QPushButton("Zurück")
        back.clicked.connect(self.leave)
        self.title = QLabel()
        self.title.setObjectName("head")
        folder, name, trash = QPushButton("Im Ordner zeigen"), QPushButton("Umbenennen"), QPushButton("Löschen")
        folder.clicked.connect(lambda: self.a.window.gallery.show_file(self.clip.path))
        name.clicked.connect(lambda: self._with_closed(self.a.window.gallery.rename))
        trash.clicked.connect(lambda: self._with_closed(self.a.window.gallery.delete))
        self.file_buttons = (back, name, trash)
        row.addWidget(back)
        row.addWidget(self.title, 1)
        for b in (folder, name, trash):
            row.addWidget(b)
        col.addLayout(row)
        self.screen = Screen()
        self.screen.clicked.connect(self.toggle)
        col.addWidget(self.screen, 1)
        self.line = Timeline()
        self.line.seek.connect(self.seek)
        self.line.trimmed.connect(self._trimmed)
        col.addWidget(self.line)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.play_button = QPushButton("Abspielen")
        self.play_button.setMinimumWidth(100)
        self.play_button.clicked.connect(self.toggle)
        self.time = QLabel()
        self.time.setMinimumWidth(130)
        set_in, set_out, whole = QPushButton("Anfang hier"), QPushButton("Ende hier"), QPushButton("Ganzer Clip")
        set_in.setToolTip("Taste I")
        set_out.setToolTip("Taste O")
        set_in.clicked.connect(self.mark_in)
        set_out.clicked.connect(self.mark_out)
        whole.clicked.connect(self.whole)
        self.length = QLabel()
        self.length.setObjectName("dim")
        self.next_mark = QPushButton("Nächste Marke")
        self.next_mark.setToolTip("Taste M")
        self.next_mark.clicked.connect(self.jump)
        for w in (self.play_button, self.time, set_in, set_out, whole, self.next_mark):
            row.addWidget(w)
        row.addStretch(1)
        row.addWidget(self.length)
        col.addLayout(row)
        row = QHBoxLayout()
        self.panel_buttons = []
        for i, text in enumerate(("Tonspuren", "Effekte")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setObjectName("tab")
            b.clicked.connect(lambda _=False, i=i: self.show_panel(i))
            self.panel_buttons.append(b)
            row.addWidget(b)
        self.fx_buttons = []
        self.sound_reset = QPushButton("Ton zurücksetzen")
        self.sound_reset.clicked.connect(self._reset_sound)
        row.addStretch(1)
        for kind in fx.NAMES:
            b = QPushButton(f"+ {fx.NAMES[kind]}")
            b.clicked.connect(lambda _=False, kind=kind: self.add_effect(kind))
            self.fx_buttons.append(b)
            row.addWidget(b)
        row.addWidget(self.sound_reset)
        col.addLayout(row)
        self.track_area = QScrollArea()
        self.track_area.setWidgetResizable(True)
        self.track_area.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget "
                                      "{ background: transparent; border: none; }")
        self.fx_area = QScrollArea()
        self.fx_area.setWidgetResizable(True)
        self.fx_area.setStyleSheet(self.track_area.styleSheet())
        col.addWidget(self.track_area)
        col.addWidget(self.fx_area)
        self.rows, self.lanes = [], []
        row = QHBoxLayout()
        row.setSpacing(10)
        self.keep = QCheckBox("Tonspuren im neuen Clip einzeln behalten")
        self.keep.setChecked(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.hide()
        self.save = QPushButton("Als neuen Clip speichern")
        self.save.setObjectName("primary")
        self.save.clicked.connect(lambda: self.export("schnitt"))
        self.discord = QPushButton("Für Discord")
        self.discord.clicked.connect(lambda: self.export("discord"))
        row.addWidget(self.keep)
        row.addWidget(self.bar, 1)
        row.addStretch(1)
        row.addWidget(self.discord)
        row.addWidget(self.save)
        col.addLayout(row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.loaded.connect(self._loaded)
        self.strip_ready.connect(self._strip)
        self.frame_ready.connect(self._frame)
        self.progress.connect(lambda v: self.bar.setValue(int(v * 1000)))
        self.exported.connect(self._exported)
        self.music_ready.connect(self._music)
        self.screen.picked.connect(self._zoom_here)
        self._zoom_target = None
        self.panel = 0
        for key, fn in ((Qt.Key.Key_Space, self.toggle), (Qt.Key.Key_I, self.mark_in), (Qt.Key.Key_O, self.mark_out),
                        (Qt.Key.Key_Left, lambda: self.step(-1)), (Qt.Key.Key_Right, lambda: self.step(1)),
                        (Qt.Key.Key_M, self.jump), (Qt.Key.Key_Escape, self.leave)):
            s = QShortcut(QKeySequence(key), self)
            s.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            s.activated.connect(fn)

    # ---------- Öffnen und Schließen ----------
    def open(self, clip):
        self.close_media()
        self.clip, self.token = clip, object()
        token = self.token
        self.title.setText(clip.path.stem)
        self.title.setToolTip(str(clip.path))
        self.screen.text = "Clip wird geladen …"
        self.screen.set_image(None)
        self.line.strip, self.line.marks = [], []
        self.save.setEnabled(False)
        self.discord.setEnabled(False)
        self.next_mark.hide()
        self.panel = 0
        self._fill_tracks()
        self._fill_effects()

        def work():
            try:
                ffmpeg = find_ffmpeg()
                if not ffmpeg:
                    raise ClipError("FFmpeg fehlt. Installiere SpdlyClips noch einmal.")
                result = media.Media(clip.path, ffmpeg)
            except Exception as e:
                result = e
            self.loaded.emit(token, result)
        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, token, result):
        if token is not self.token:
            if isinstance(result, media.Media):
                result.close()
            return
        if isinstance(result, Exception):
            self.screen.text = str(result)
            self.screen.update()
            return
        self.media, self.player = result, media.Player(result)
        self.screen.text = ""
        ln = self.line
        ln.total = ln.end = result.seconds
        ln.start = ln.pos = 0.0
        ln.min_len = min(result.seconds, max(1 / result.fps, 0.1))
        self.save.setEnabled(True)
        self.discord.setEnabled(True)
        self.discord.setToolTip(f"Speichert die Auswahl unter {self.cfg['discord_mb']} MB und kopiert sie")
        ln.marks = result.marks
        self.next_mark.setVisible(bool(result.marks))
        self._shown = -1
        self._fill_tracks()
        self._fill_effects()
        self._trimmed()
        self.reader = media.FrameReader(result, lambda i, rgb: self.frame_ready.emit(token, i, to_image(rgb)))
        self.timer.start(15)

        def strip():
            imgs = media.film_strip(result.path, result.frames, 14, 52, lambda: token is not self.token)
            self.strip_ready.emit(token, [to_image(i) for i in imgs])
        threading.Thread(target=strip, daemon=True).start()

    def _strip(self, token, images):
        if token is self.token:
            self.line.strip = images
            self.line.update()

    def _frame(self, token, _index, image):
        if token is self.token:
            self.screen.set_image(image)

    def close_media(self):
        self.token = None
        self.timer.stop()
        if self.player:
            self.player.pause()
        if self.reader:
            self.reader.close()
        if self.media:
            self.media.close()
        self.media = self.player = self.reader = None
        self.play_button.setText("Abspielen")

    def leave(self):
        if self.exporting:
            return
        self.close_media()
        self.closed.emit()

    def _with_closed(self, action):
        """Datei muss für Umbenennen und Löschen freigegeben sein."""
        clip = self.clip
        self.close_media()
        action(clip)
        self.closed.emit()

    def suspend(self):
        if self.player and self.player.playing:
            self.toggle()

    # ---------- Tonspuren ----------
    def _fill_tracks(self):
        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(6)
        self.rows = []
        tracks = self.media.tracks if self.media else []
        for t in tracks:
            w = QWidget()
            row = QHBoxLayout(w)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(12)
            box = QCheckBox(t.name if t.name != media.TOTAL else "PC-Ton gesamt (alle Programme)")
            box.setFixedWidth(230)
            box.setChecked(t.on)
            wave = Wave(t, self.line)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 200)
            slider.setPageStep(10)
            slider.setValue(t.volume)
            slider.setFixedWidth(130)
            slider.setAccessibleName(f"Lautstärke {t.name}")
            label = QLabel(f"{t.volume} %")
            label.setFixedWidth(48)
            wave.active = t.on
            box.toggled.connect(lambda v, t=t, wave=wave: self._change_track(t, wave, on=v))
            slider.valueChanged.connect(lambda v, t=t, wave=wave, label=label: (
                label.setText(f"{v} %"), self._change_track(t, wave, volume=v)))
            row.addWidget(box)
            row.addWidget(wave, 1)
            row.addWidget(slider)
            row.addWidget(label)
            col.addWidget(w)
            self.rows.append(wave)
        if not tracks:
            hint = QLabel("Dieser Clip hat keinen Ton." if self.media else "")
            hint.setObjectName("dim")
            col.addWidget(hint)
        col.addStretch(1)
        self.track_area.setWidget(body)
        self.track_area.setFixedHeight(min(max(len(tracks), 1), 5) * 36 + 4)
        self.keep.setVisible(len(tracks) > 1)
        self.sound_reset.setEnabled(bool(self.media and self.media.custom))
        self.show_panel(self.panel)

    # ---------- Effekte ----------
    def show_panel(self, index):
        self.panel = index
        for i, b in enumerate(self.panel_buttons):
            b.setChecked(i == index)
        self.track_area.setVisible(index == 0)
        self.fx_area.setVisible(index == 1)
        self.sound_reset.setVisible(index == 0 and bool(self.media and self.media.tracks))
        for b in self.fx_buttons:
            b.setVisible(index == 1)
            b.setEnabled(self.media is not None)

    def add_effect(self, kind):
        m = self.media
        if not m:
            return
        if kind == "musik":
            path, _ = QFileDialog.getOpenFileName(self, "Musik auswählen", "",
                                                  "Musik (*.mp3 *.wav *.m4a *.ogg *.flac *.aac *.opus *.wma)")
            if path:
                token = self.token

                def work():
                    try:
                        result = m.load_music(path)
                    except Exception as e:
                        result = e
                    self.music_ready.emit(token, os.path.basename(path), result)
                threading.Thread(target=work, daemon=True).start()
            return
        start = min(max(self.player.time(), 0), max(0, m.seconds - 0.5))
        length = 2.0 if kind != "tempo" else 1.0
        m.effects.append(fx.Effect(kind, start, min(start + length, m.seconds)))
        self._effects_changed()
        self._fill_effects()

    def _music(self, token, name, result):
        if token is not self.token or not self.media:
            return
        if isinstance(result, Exception):
            self.a.show_message("Musik", str(result))
            return
        m, start = self.media, self.line.start
        end = min(self.line.end, float(m.map.to_src(float(m.map.to_out(start)) + len(result) / media.RATE)))
        m.effects.append(fx.Effect("musik", start, max(end, start + 0.1), name=name, music=result))
        self._effects_changed()
        self._fill_effects()

    def _effects_changed(self):
        self.media.update_effects()
        self._shown = -1                                          # Bild neu zeichnen
        self._trimmed()

    def _remove_effect(self, effect):
        self.media.effects = [e for e in self.media.effects if e is not effect]
        self._effects_changed()
        self._fill_effects()

    def _pick_zoom(self, effect):
        """Zeigt das ganze Bild, damit man die Stelle anklicken kann."""
        self.suspend()
        self._zoom_target = effect
        self._zoom_factor = effect.factor
        effect.factor = 1.0
        self.player.seek((effect.start + effect.end) / 2)
        self._shown = -1
        self.screen.set_picking(True)
        self.length.setText("Klicke im Bild auf die Stelle zum Heranzoomen")

    def _zoom_here(self, x, y):
        e, self._zoom_target = self._zoom_target, None
        if e is not None and self.media:
            e.x, e.y, e.factor = x, y, self._zoom_factor
            self._effects_changed()

    def _cancel_pick(self):
        if self._zoom_target is not None:
            self.screen.set_picking(False)
            self._zoom_target.factor, self._zoom_target = self._zoom_factor, None

    def _fill_effects(self):
        self._cancel_pick()
        body = QWidget()
        col = QVBoxLayout(body)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(6)
        self.lanes = []
        items = self.media.effects if self.media else []
        for e in items:
            w = QWidget()
            row = QHBoxLayout(w)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            name = QLabel(fx.NAMES[e.kind])
            name.setFixedWidth(52)
            lane = Lane(e, self.line)
            lane.changed.connect(self._effects_changed)
            row.addWidget(name)
            row.addWidget(lane, 1)
            box = QWidget()                                       # gleiche Breite, damit die Balken übereinander liegen
            box.setFixedWidth(430)
            inner = QHBoxLayout(box)
            inner.setContentsMargins(0, 0, 0, 0)
            inner.setSpacing(8)
            for control in self._controls(e):
                inner.addWidget(control)
            if e.kind != "text":
                inner.addStretch(1)
            row.addWidget(box)
            remove = QPushButton("Entfernen")
            remove.clicked.connect(lambda _=False, e=e: self._remove_effect(e))
            row.addWidget(remove)
            col.addWidget(w)
            self.lanes.append(lane)
        if not items:
            hint = QLabel("Füge oben einen Effekt hinzu. Den Balken kannst du verschieben und an den Rändern ziehen.")
            hint.setObjectName("dim")
            col.addWidget(hint)
        col.addStretch(1)
        self.fx_area.setWidget(body)
        self.fx_area.setFixedHeight(min(max(len(items), 1), 4) * 42 + 4)
        self.show_panel(self.panel)

    def _controls(self, e):
        def combo(options, attr):
            box = QComboBox()
            for text, value in options:
                box.addItem(text, value)
            box.setCurrentIndex(max(0, box.findData(getattr(e, attr))))

            def changed(_):
                setattr(e, attr, box.currentData())
                self._effects_changed()
            box.activated.connect(changed)
            return box
        if e.kind == "tempo":
            return [combo([("25 % (Zeitlupe)", 0.25), ("50 % (Zeitlupe)", 0.5), ("75 %", 0.75), ("150 %", 1.5),
                           ("200 % (Zeitraffer)", 2.0), ("400 % (Zeitraffer)", 4.0)], "speed")]
        if e.kind == "zoom":
            spot = QPushButton("Stelle wählen")
            spot.clicked.connect(lambda: self._pick_zoom(e))
            return [combo([("1,5-fach", 1.5), ("2-fach", 2.0), ("3-fach", 3.0), ("4-fach", 4.0)], "factor"), spot]
        if e.kind == "text":
            edit = QLineEdit(e.text)
            edit.setMaxLength(120)
            edit.setMinimumWidth(150)

            def typed(text):
                e.text = text
                self._shown = -1
            edit.textChanged.connect(typed)
            return [edit, combo([("Oben", "oben"), ("Mitte", "mitte"), ("Unten", "unten")], "place"),
                    combo([("Klein", 0.06), ("Mittel", 0.09), ("Groß", 0.15)], "size"),
                    combo([("Weiß", "#FFFFFF"), ("Gold", GOLD), ("Rot", "#FF4B3E")], "color")]
        label = QLabel(self.fontMetrics().elidedText(e.name, Qt.TextElideMode.ElideMiddle, 150))
        label.setToolTip(e.name)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 150)
        slider.setValue(e.volume)
        slider.setFixedWidth(110)
        slider.setToolTip("Lautstärke der Musik")
        slider.valueChanged.connect(lambda v: setattr(e, "volume", v))
        return [label, slider]

    def jump(self):
        """Springt zur nächsten Marke, nach der letzten wieder zur ersten."""
        if self.media and self.media.marks:
            now = self.player.time()
            self.seek(next((m for m in self.media.marks if m > now + 0.05), self.media.marks[0]))

    def _change_track(self, track, wave, on=None, volume=None):
        if on is not None:
            track.on = wave.active = on
        if volume is not None:
            track.volume = volume
        self.media.custom = True
        self.sound_reset.setEnabled(True)
        wave.update()

    def _reset_sound(self):
        self.media.reset()
        self._fill_tracks()

    # ---------- Abspielen und Zuschneiden ----------
    def toggle(self):
        if not self.player:
            return
        if self.player.playing:
            self.player.pause()
        else:
            t = self.player.time()
            if t < self.line.start - 0.01 or t >= self.line.end - 0.03:
                self.player.seek(self.line.start)
            self.player.play()
        self.play_button.setText("Pause" if self.player.playing else "Abspielen")

    def seek(self, t):
        if self.player:
            self.player.seek(t)
            self._tick()

    def step(self, frames):
        if self.player:
            self.suspend()
            index = min(max(int(self.player.time() * self.media.fps + 1e-3) + frames, 0), self.media.frames - 1)
            self.seek((index + 0.01) / self.media.fps)

    def mark_in(self):
        if self.player:
            self.line.start = min(self.player.time(), self.line.end - self.line.min_len)
            self._trimmed()

    def mark_out(self):
        if self.player:
            self.line.end = max(min(self.player.time() + 1 / self.media.fps, self.line.total),
                                self.line.start + self.line.min_len)
            self._trimmed()

    def whole(self):
        if self.player:
            self.line.start, self.line.end = 0.0, self.line.total
            self._trimmed()

    def _trimmed(self):
        if self.media:
            tmap = self.media.map
            self.length.setText(f"Neuer Clip: {clock(float(tmap.to_out(self.line.end) - tmap.to_out(self.line.start)), 1)}")
        self.line.update()
        for w in self.rows + self.lanes:
            w.update()

    def _tick(self):
        if not self.player:
            return
        t = self.player.time()
        if self.player.playing and t >= self.line.end - 0.5 / self.media.fps:
            self.player.pause()
            self.player.seek(self.line.end - 0.5 / self.media.fps)
            self.play_button.setText("Abspielen")
            t = self.player.time()
        index = min(int(t * self.media.fps + 1e-3), self.media.frames - 1)
        ratio = self.devicePixelRatioF()
        key = (index, self.screen.width(), self.screen.height())
        if key == self._shown:
            return
        self._shown = key
        self.reader.request(index, max(2, int(key[1] * ratio)), max(2, int(key[2] * ratio)))
        self.line.pos = t
        self.line.update()
        for w in self.rows + self.lanes:
            w.update()
        self.time.setText(f"{clock(t, 1)} / {clock(self.media.seconds, 1)}")

    # ---------- Speichern ----------
    def export(self, kind):
        if self.exporting:
            self.cancel = True
            return
        if not self.media:
            return
        self.suspend()
        self._cancel_pick()
        m = self.media
        first = round(self.line.start * m.fps)
        last = min(max(round(self.line.end * m.fps), first + 1), m.frames)
        self.exporting, self.cancel = True, False
        self.save.setText("Abbrechen")
        self.bar.setValue(0)
        self.bar.show()
        self.keep.hide()
        self.discord.hide()
        for w in (self.track_area, self.fx_area, *self.fx_buttons):
            w.setEnabled(False)
        self.line.setEnabled(False)
        self.sound_reset.setEnabled(False)
        for b in self.file_buttons:
            b.setEnabled(False)
        limit = self.cfg["discord_mb"]
        keep, quality = self.keep.isChecked(), max(QUALITY[self.cfg["quality"]] - 2, 14)

        def work():
            try:
                if kind == "discord":
                    result = media.export_small(m, first, last, limit, self.progress.emit, lambda: self.cancel)
                else:
                    result = encode_with_fallback(self.a, m.ffmpeg, lambda enc: media.export_cut(
                        m, first, last, enc, quality, keep, self.progress.emit, lambda: self.cancel))
                self.exported.emit(result, None, kind)
            except Exception as e:
                self.exported.emit(None, e, kind)
        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()

    def _exported(self, path, error, kind):
        self.exporting = False
        self.save.setText("Als neuen Clip speichern")
        self.bar.hide()
        self.keep.setVisible(bool(self.media and len(self.media.tracks) > 1))
        self.discord.show()
        for w in (self.track_area, self.fx_area, *self.fx_buttons):
            w.setEnabled(True)
        self.line.setEnabled(True)
        self.sound_reset.setEnabled(bool(self.media and self.media.custom))
        for b in self.file_buttons:
            b.setEnabled(True)
        if error:
            self.a.show_message("Speichern", f"Der Schnitt konnte nicht gespeichert werden: {error}")
        elif path:
            self.a.window.gallery.refresh()
            if kind == "discord":
                data = QMimeData()
                data.setUrls([QUrl.fromLocalFile(str(path))])
                QApplication.clipboard().setMimeData(data)
                self.length.setText(f"{path.stat().st_size / 1e6:.1f} MB, kopiert. Drücke in Discord Strg+V.".replace(".", ",", 1))
            else:
                self.length.setText(f"Gespeichert: {path.name}")

    def shutdown(self):
        self.cancel = True
        if self.exporting:
            self._worker.join(5)
        self.close_media()


class Studio(QStackedWidget):
    """Galerie und Schnittfenster teilen sich eine Seite."""

    def __init__(self, gallery, editor):
        super().__init__()
        self.gallery, self.editor = gallery, editor
        self.addWidget(gallery)
        self.addWidget(editor)
        gallery.opened.connect(self._open)
        editor.closed.connect(self._back)

    def _open(self, clip):
        self.setCurrentWidget(self.editor)
        self.editor.open(clip)
        self.editor.setFocus()

    def _back(self):
        self.setCurrentWidget(self.gallery)
        self.gallery.refresh()
