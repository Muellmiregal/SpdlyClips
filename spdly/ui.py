# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Oberfläche: Hauptfenster, Einstellungen, Infobereich und Benachrichtigungen."""
import os
import shutil
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QStandardPaths, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog,
                               QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QSizePolicy, QSlider, QSpinBox, QStackedWidget,
                               QSystemTrayIcon, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from . import APP_NAME, AUTHOR, VERSION, updater, win
from .core import Core
from .recorder import LABELS
from .studio import Editor, Gallery, Screen, Studio, to_image

ASSETS = Path(__file__).resolve().parent / "assets"
GOLD, BG, PANEL, LINE, TEXT, DIM = "#F5C22B", "#0D0C08", "#17150E", "#3A3420", "#F4F0E2", "#B5AD94"
STYLE = f"""
* {{ font-family: 'Segoe UI', 'DejaVu Sans', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox {{ background: {BG}; }}
QLabel, QCheckBox, QRadioButton {{ background: transparent; }}
QLabel#title {{ font-size: 20pt; font-weight: 700; color: {GOLD}; }}
QLabel#dim {{ color: {DIM}; }}
QLabel#head {{ color: {GOLD}; font-weight: 600; }}
QWidget#side {{ background: {PANEL}; border-right: 1px solid {LINE}; }}
QPushButton#nav {{ background: transparent; border: none; border-left: 3px solid transparent; border-radius: 0;
  text-align: left; padding: 11px 18px; font-size: 11pt; color: {DIM}; }}
QPushButton#nav:hover, QPushButton#nav:focus {{ color: {TEXT}; background: #1F1B11; }}
QPushButton#nav:checked {{ color: {GOLD}; border-left-color: {GOLD}; background: #241F10; }}
QProgressBar {{ background: {LINE}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #5A5030; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QPushButton, QCheckBox, QRadioButton, QTabBar {{ outline: none; }}
QCheckBox:focus, QRadioButton:focus {{ color: {GOLD}; }}
QPushButton#tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
  padding: 6px 4px; margin-right: 12px; color: {DIM}; font-weight: 600; }}
QPushButton#tab:checked {{ color: {GOLD}; border-bottom-color: {GOLD}; }}
QPushButton#tab:hover, QPushButton#tab:focus {{ color: {TEXT}; }}
QTabWidget::pane {{ border: 1px solid {LINE}; border-radius: 8px; background: {PANEL}; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {DIM}; padding: 9px 18px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {GOLD}; border-bottom: 2px solid {GOLD}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QPushButton {{ background: #241F10; border: 1px solid {LINE}; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover, QPushButton:focus {{ border-color: {GOLD}; }}
QPushButton:disabled {{ color: #77705C; }}
QPushButton#primary {{ background: {GOLD}; color: #14110A; font-weight: 600; border: 1px solid {GOLD}; }}
QPushButton#primary:hover {{ background: #FFD65A; }}
QLineEdit, QComboBox, QSpinBox {{ background: {BG}; border: 1px solid {LINE}; border-radius: 6px; padding: 6px 8px;
  selection-background-color: {GOLD}; selection-color: #14110A; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {GOLD}; }}
QComboBox QAbstractItemView {{ background: {BG}; border: 1px solid {LINE}; selection-background-color: #4A3C10; }}
QComboBox:disabled, QSpinBox:disabled {{ color: #77705C; }}
QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {GOLD}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {GOLD}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
QSlider {{ background: transparent; min-height: 22px; }}
QSlider::sub-page:horizontal:disabled {{ background: #77705C; }}
QSlider::handle:horizontal:disabled {{ background: #77705C; }}
QTableWidget {{ background: {BG}; border: 1px solid {LINE}; border-radius: 6px; gridline-color: {LINE}; }}
QTableWidget::item:selected {{ background: #4A3C10; }}
QHeaderView::section {{ background: {PANEL}; color: {DIM}; border: none; padding: 6px; }}
QMenu {{ background: {PANEL}; border: 1px solid {LINE}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px; border-radius: 4px; }}
QMenu::item:selected {{ background: #4A3C10; }}
QMenu::item:disabled {{ color: {DIM}; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE}; }}
"""


def app_icon():
    icon = QIcon(str(ASSETS / "spdly.ico"))
    return icon if not icon.isNull() else QIcon(str(ASSETS / "spdly-logo-512.png"))


def time_text(sec):
    return f"{sec} Sek." if sec < 60 else f"{sec // 60}:{sec % 60:02d} Min."


def play_sound(path, wait=False):
    if sys.platform == "win32":
        import winsound
        try:
            winsound.PlaySound(str(path), winsound.SND_FILENAME | (0 if wait else winsound.SND_ASYNC))
        except RuntimeError:
            pass


NOTICE = 2
THIRD_PARTY = ASSETS / "DRITTANBIETER.txt"


class Notice(QDialog):
    """Einmaliger Hinweis vor der ersten Aufnahme. Nichts ist vorausgewählt, was andere betrifft."""

    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME}: Bevor es losgeht")
        self.setWindowIcon(app_icon())
        self.setMinimumWidth(560)
        col = QVBoxLayout(self)
        col.setContentsMargins(26, 22, 26, 20)
        col.setSpacing(12)
        title = QLabel("Gespräche aufnehmen")
        title.setObjectName("head")
        text = QLabel("Private Gespräche darfst du in Deutschland nur aufnehmen, wenn alle Beteiligten vorher einverstanden "
                      "sind. Sonst kann das strafbar sein (§ 201 StGB). Das gilt schon für die Aufnahme, nicht erst für "
                      "das Teilen, und auch für Sprachchats im Spiel oder im Browser.")
        text.setWordWrap(True)
        self.without = QRadioButton("Discord-App nicht aufnehmen")
        self.with_ = QRadioButton("Discord-App aufnehmen. Ich hole vorher das Einverständnis von allen ein.")
        (self.with_ if cfg["discord_audio"] else self.without).setChecked(True)
        start = QLabel("Windows-Start")
        start.setObjectName("head")
        self.autostart = QCheckBox("SpdlyClips mit Windows starten und sofort aufnehmen")
        self.autostart.setChecked(cfg["autostart"])
        head = QLabel("Updates")
        head.setObjectName("head")
        self.updates = QCheckBox("Automatisch auf GitHub nach neuen Versionen suchen")
        self.updates.setChecked(cfg["auto_update"])
        info = QLabel("Dabei erhält GitHub (USA) deine IP-Adresse. SpdlyClips selbst sammelt keine Daten. Aufnahmen "
                      "bleiben auf deinem PC. Alles kannst du in den Einstellungen ändern.")
        info.setObjectName("dim")
        info.setWordWrap(True)
        ok = QPushButton("Verstanden")
        ok.setObjectName("primary")
        ok.clicked.connect(self.accept)
        for w in (title, text, self.without, self.with_):
            col.addWidget(w)
        col.addSpacing(6)
        for w in (start, self.autostart, head, self.updates, info):
            col.addWidget(w)
        col.addSpacing(8)
        col.addWidget(ok, 0, Qt.AlignmentFlag.AlignRight)
        for label in (text, info):                       # umbrochener Text braucht seine volle Höhe
            label.ensurePolished()
            label.setMinimumHeight(label.heightForWidth(500))


class Bridge(QObject):
    """Bringt Meldungen aus den Hintergrund-Threads in die Oberfläche."""
    message = Signal(str, str)
    state = Signal(str)
    saved = Signal(str, float)
    hotkey = Signal()
    test_done = Signal(object)
    test_played = Signal()
    marker = Signal()
    marked = Signal()
    update_found = Signal(object, str, bool)
    update_ready = Signal(object, object)
    update_progress = Signal(float)


class LevelBar(QWidget):
    """Mikrofonpegel mit Schwelle. Gold = Mikrofon offen."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(26)
        self.db, self.open, self.threshold = -90.0, False, None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#241F10"))
        p.drawRoundedRect(QRectF(0, 7, w, h - 14), 6, 6)
        level = max(0.0, min(1.0, (self.db + 80) / 80))
        if level > 0.01:
            p.setBrush(QColor(GOLD if self.open else "#6E674F"))
            p.drawRoundedRect(QRectF(0, 7, w * level, h - 14), 6, 6)
        if self.threshold is not None:
            p.setBrush(QColor(TEXT))
            p.drawRect(QRectF(w * (self.threshold + 80) / 80 - 1, 1, 3, h - 2))


class HotkeyButton(QPushButton):
    changed = Signal(dict)
    capturing = Signal(bool)

    def __init__(self, text):
        super().__init__(text)
        self.text0, self.active = text, False
        self.clicked.connect(self._begin)

    def _begin(self):
        self.active = True
        self.setText("Taste drücken … (Esc = Abbrechen)")
        self.capturing.emit(True)
        self.grabKeyboard()

    def _finish(self, value=None):
        if not self.active:
            return
        self.active = False
        self.releaseKeyboard()
        if value:
            self.changed.emit(value)
        self.setText(self.text0)
        self.capturing.emit(False)

    def focusOutEvent(self, e):
        self._finish()
        super().focusOutEvent(e)

    def keyPressEvent(self, e):
        if not self.active:
            return super().keyPressEvent(e)
        key = e.key()
        if key == Qt.Key.Key_Escape:
            return self._finish()
        if key in (Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_AltGr, Qt.Key.Key_Meta, 0):
            return
        m, mods, parts = e.modifiers(), 0, []
        for flag, bit, label in ((Qt.KeyboardModifier.ControlModifier, win.MOD_CTRL, "Strg"),
                                 (Qt.KeyboardModifier.AltModifier, win.MOD_ALT, "Alt"),
                                 (Qt.KeyboardModifier.ShiftModifier, win.MOD_SHIFT, "Umschalt"),
                                 (Qt.KeyboardModifier.MetaModifier, win.MOD_WIN, "Win")):
            if m & flag:
                mods |= bit
                parts.append(label)
        vk = e.nativeVirtualKey()
        from PySide6.QtGui import QKeySequence
        name = QKeySequence(key).toString(QKeySequence.SequenceFormat.NativeText)
        typing = not (0x70 <= vk <= 0x87 or vk in (0x13, 0x21, 0x22, 0x23, 0x24, 0x2C, 0x2D, 0x91))
        if typing and not mods & (win.MOD_CTRL | win.MOD_ALT | win.MOD_WIN):
            self.setText("Bitte F-Taste oder mit Strg/Alt kombinieren")
            return
        self._finish({"vk": int(vk), "mods": mods, "name": "+".join(parts + [name])})


class MainWindow(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.a, self.cfg = app, app.cfg
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1120, 780)
        self.setMinimumSize(1000, 660)
        root = QWidget()
        self.setCentralWidget(root)
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.gallery, self.editor = Gallery(app), Editor(app)
        self.studio = Studio(self.gallery, self.editor)
        self.pages = QStackedWidget()
        self.track_rows = {}
        for page in (self._live_page(), self.studio, self._settings_page()):
            self.pages.addWidget(page)
        row.addWidget(self._sidebar())
        row.addWidget(self.pages, 1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(50)
        self._ticks = 0
        self.set_state(app.core.state)
        self.go(0)

    # ---------- Aufbau ----------
    def _sidebar(self):
        side = QWidget()
        side.setObjectName("side")
        side.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        side.setFixedWidth(200)
        col = QVBoxLayout(side)
        col.setContentsMargins(0, 20, 0, 12)
        col.setSpacing(2)
        logo = QLabel()
        logo.setPixmap(QPixmap(str(ASSETS / "spdly-logo-512.png")).scaled(
            84, 84, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name = QLabel(APP_NAME)
        name.setObjectName("title")
        name.setStyleSheet("font-size: 16pt;")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(logo)
        col.addWidget(name)
        col.addSpacing(18)
        self.nav = []
        for i, text in enumerate(("Live", "Clips", "Einstellungen")):
            b = QPushButton(text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, i=i: self.go(i))
            col.addWidget(b)
            self.nav.append(b)
        col.addStretch(1)
        self.update_button = QPushButton()
        self.update_button.setObjectName("primary")
        self.update_button.clicked.connect(self.a.offer_update)
        self.update_button.hide()
        wrap = QHBoxLayout()
        wrap.setContentsMargins(16, 0, 16, 12)
        wrap.addWidget(self.update_button)
        col.addLayout(wrap)
        self.state_label = QLabel()
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(self.state_label)
        col.addSpacing(8)
        foot = QLabel(f"von {AUTHOR}\nKI-generiert")
        foot.setObjectName("dim")
        foot.setStyleSheet("font-size: 8pt;")
        foot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(foot)
        return side

    def go(self, index):
        if index != 1:
            self.editor.suspend()
        self.pages.setCurrentIndex(index)
        for i, b in enumerate(self.nav):
            b.setChecked(i == index)
        if index == 1:
            self.gallery.refresh()

    def _live_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(24, 20, 24, 20)
        col.setSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(10)
        title = QLabel("Live")
        title.setObjectName("title")
        self.source_label = QLabel()
        self.source_label.setObjectName("dim")
        self.source_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.toggle = QPushButton()
        self.toggle.clicked.connect(self.a.toggle)
        clip = QPushButton("Clip speichern")
        clip.setObjectName("primary")
        clip.clicked.connect(self.a.core.save_clip)
        row.addWidget(title)
        row.addSpacing(6)
        row.addWidget(self.source_label, 1)
        row.addWidget(self.toggle)
        row.addWidget(clip)
        col.addLayout(row)
        self.preview = Screen()
        col.addWidget(self.preview, 1)
        self.hint = QLabel()
        self.hint.setObjectName("dim")
        col.addWidget(self.hint)
        head = QLabel("Tonspuren im nächsten Clip")
        head.setObjectName("head")
        col.addWidget(head)
        self.track_box = QVBoxLayout()
        self.track_box.setSpacing(4)
        col.addLayout(self.track_box)
        return page

    def _settings_page(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(24, 20, 24, 20)
        col.setSpacing(12)
        title = QLabel("Einstellungen")
        title.setObjectName("title")
        col.addWidget(title)
        self.tabs = QTabWidget()
        for widget, text in ((self._tab_general(), "Allgemein"), (self._tab_source(), "Bild"),
                             (self._tab_tracks(), "Tonspuren"), (self._tab_audio(), "Mikrofon"),
                             (self._tab_games(), "Spiele")):
            self.tabs.addTab(widget, text)
        col.addWidget(self.tabs, 1)
        return page

    def _update_live(self):
        core = self.a.core
        running = core.session is not None and not core.capture.paused
        name = self.cfg["hotkey"]["name"]
        sec = self.cfg["clip_seconds"]
        s = core.session
        n = sum(1 for m in list(s.marks) if s.clock.now() - m <= sec) if s else 0
        marks = f"   ·   {n} Marke{'n' if n > 1 else ''} im nächsten Clip" if n else ""
        self.hint.setText(f"{name} speichert die letzten {time_text(sec)}   ·   "
                          f"{self.cfg['marker_key']['name']} markiert den Moment{marks}")
        self.source_label.setText(core.capture.describe() if core.session else "")
        self.preview.text = "" if running else "Wartet auf ein Spiel" if core.session else \
            "Startet …" if core.wanted else "Die Aufnahme ist aus"
        img = core.capture.preview(int(self.preview.width() * self.devicePixelRatioF()),
                                   int(self.preview.height() * self.devicePixelRatioF())) if core.session else None
        self.preview.set_image(to_image(img) if img is not None else None)

    # ---------- Bausteine ----------
    @staticmethod
    def _page():
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(20, 18, 20, 18)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        return page, form

    @staticmethod
    def _hint(text):
        lab = QLabel(text)
        lab.setObjectName("dim")
        lab.setWordWrap(True)
        return lab

    def _check(self, text, key):
        box = QCheckBox(text)
        box.setChecked(self.cfg[key])
        box.toggled.connect(lambda v: self.a.change(key, v))
        return box

    def _combo(self, key, items):
        box = QComboBox()
        for label, value in items:
            box.addItem(label, value)
        box.setCurrentIndex(max(0, box.findData(self.cfg[key])))
        box.currentIndexChanged.connect(lambda _: self.a.change(key, box.currentData()))
        return box

    def _slider(self, key, lo, hi, fmt, step=1):
        row = QHBoxLayout()
        row.setSpacing(10)
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setPageStep(step * 5)
        s.setValue(self.cfg[key])
        lab = QLabel(fmt(self.cfg[key]))
        lab.setMinimumWidth(64)
        lab.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def moved(v):
            lab.setText(fmt(v))
            self.a.change(key, v)
        s.valueChanged.connect(moved)
        row.addWidget(s, 1)
        row.addWidget(lab)
        row.slider = s
        return row

    # ---------- Reiter ----------
    def _tab_general(self):
        page, form = self._page()
        row = QHBoxLayout()
        row.setSpacing(10)
        sl = QSlider(Qt.Orientation.Horizontal)
        sp = QSpinBox()
        for w in (sl, sp):
            w.setRange(1, 300)
            w.setValue(self.cfg["clip_seconds"])
        sp.setSuffix(" Sek.")
        sp.setMinimumWidth(110)
        text = QLabel(time_text(self.cfg["clip_seconds"]))
        text.setMinimumWidth(80)

        def length(v):
            for w in (sl, sp):
                w.blockSignals(True)
                w.setValue(v)
                w.blockSignals(False)
            text.setText(time_text(v))
            self.a.change("clip_seconds", v)
        sl.valueChanged.connect(length)
        sp.valueChanged.connect(length)
        self.length_slider = sl
        row.addWidget(sl, 1)
        row.addWidget(sp)
        row.addWidget(text)
        form.addRow("Cliplänge", row)
        form.addRow("", self._hint("1 Sekunde bis 5 Minuten. Machst du den Clip länger, muss sich der Puffer "
                                   "erst entsprechend füllen."))
        self.hotkey = HotkeyButton(self.cfg["hotkey"]["name"])
        self.hotkey.capturing.connect(self.a.hotkey_capture)
        self.hotkey.changed.connect(lambda v: self._hotkey_changed(v, "hotkey", self.hotkey))
        form.addRow("Taste für Clips", self.hotkey)
        self.marker = HotkeyButton(self.cfg["marker_key"]["name"])
        self.marker.capturing.connect(self.a.hotkey_capture)
        self.marker.changed.connect(lambda v: self._hotkey_changed(v, "marker_key", self.marker))
        form.addRow("Taste für Marken", self.marker)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.folder = QLineEdit(self.cfg["output_dir"])
        self.folder.setReadOnly(True)
        pick, show = QPushButton("Ändern"), QPushButton("Öffnen")
        pick.clicked.connect(self._pick_folder)
        show.clicked.connect(self.a.open_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(pick)
        row.addWidget(show)
        form.addRow("Clip-Ordner", row)
        self.autostart = self._check("SpdlyClips automatisch starten und aufnehmen", "autostart")
        form.addRow("Windows-Start", self.autostart)
        form.addRow("Nach dem Speichern", self._check("Ton abspielen", "sound"))
        form.addRow("", self._check("Benachrichtigung anzeigen", "notify"))
        form.addRow("Upload-Limit Discord", self._combo("discord_mb", [
            ("10 MB", 10), ("20 MB (ohne Nitro)", 20), ("50 MB (Nitro Basic)", 50), ("100 MB", 100),
            ("500 MB (Nitro)", 500)]))
        row = QHBoxLayout()
        row.setSpacing(10)
        self.update_check = QPushButton("Nach Updates suchen")
        self.update_check.clicked.connect(lambda: self.a.check_updates(True))
        self.update_text = QLabel(f"Version {VERSION}")
        self.update_text.setObjectName("dim")
        self.update_text.setWordWrap(True)
        row.addWidget(self.update_check)
        row.addWidget(self.update_text, 1)
        form.addRow("Updates", row)
        self.auto_update = self._check("Automatisch auf GitHub suchen (GitHub erhält dabei deine IP-Adresse)", "auto_update")
        form.addRow("", self.auto_update)
        repo = QLineEdit(self.cfg["update_repo"])
        repo.setPlaceholderText("Optional: GitHub-Projekt, z. B. name/projekt")
        repo.editingFinished.connect(lambda: self.a.change("update_repo", repo.text().strip().removeprefix(
            "https://github.com/").strip("/")))
        form.addRow("", repo)
        remove = QPushButton("SpdlyClips deinstallieren")
        remove.clicked.connect(self.a.uninstall)
        row = QHBoxLayout()
        row.addWidget(remove)
        row.addStretch(1)
        form.addRow("Entfernen", row)
        about = QPushButton("Über SpdlyClips und Lizenzen")
        about.clicked.connect(self.a.about)
        row.insertWidget(1, about)
        return page

    def _tab_source(self):
        page, form = self._page()
        group = QButtonGroup(page)
        mon = QRadioButton("Fester Bildschirm: alles, was dort zu sehen ist")
        act = QRadioButton("Aktives Fenster: nur das Fenster, in dem du gerade bist")
        group.addButton(mon)
        group.addButton(act)
        (mon if self.cfg["source_mode"] == "monitor" else act).setChecked(True)
        form.addRow("Aufnehmen", mon)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.monitors = QComboBox()
        ident = QPushButton("Bildschirme identifizieren")
        ident.clicked.connect(self.a.identify)
        row.addWidget(self.monitors, 1)
        row.addWidget(ident)
        form.addRow("", row)
        form.addRow("", act)
        only = self._check("Nur Spiele aufnehmen (kein Desktop, Browser oder Chat)", "only_games")
        form.addRow("", only)

        if win.shows_border() or self.cfg["hide_border"]:
            form.addRow("", self._check("Ohne gelben Rand aufnehmen (Windows 10)", "hide_border"))
            form.addRow("", self._hint("Der Rand kommt von Windows. Ohne ihn fehlt der Mauszeiger im Clip. Bleibt das Bild "
                                       "schwarz oder ruckelt es, schalte das wieder aus."))

        def mode():
            m = mon.isChecked()
            self.monitors.setEnabled(m)
            only.setEnabled(not m)
            self.a.change("source_mode", "monitor" if m else "window")
        mon.toggled.connect(lambda _: mode())
        self.monitors.setEnabled(mon.isChecked())
        only.setEnabled(act.isChecked())
        self.fill_monitors()
        self.monitors.activated.connect(lambda _: self.a.change("monitor", self.monitors.currentData()))
        form.addRow("Auflösung", self._combo("resolution", [
            ("1280 × 720", "1280x720"), ("1920 × 1080", "1920x1080"), ("2560 × 1440", "2560x1440"),
            ("3840 × 2160 (sehr rechenintensiv)", "3840x2160")]))
        form.addRow("Bilder pro Sekunde", self._combo("fps", [("30", 30), ("60", 60)]))
        form.addRow("Qualität", self._combo("quality", [(q, q) for q in ("Niedrig", "Mittel", "Hoch", "Sehr hoch")]))
        self.encoder = QLabel("–")
        form.addRow("Encoder", self.encoder)
        form.addRow("", self._hint("Änderst du Auflösung, FPS oder Qualität, beginnt der Puffer von vorn."))
        return page

    def _tab_tracks(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 18, 20, 18)
        col.setSpacing(10)
        col.addWidget(self._check("Spiel und PC-Sound aufnehmen", "system_audio"))
        row = QHBoxLayout()
        row.setSpacing(18)
        row.addWidget(QLabel("Lautstärke im Mix"))
        row.addLayout(self._slider("system_volume", 0, 200, lambda v: f"{v} %", 5), 1)
        col.addLayout(row)
        col.addWidget(self._check("Eigene Tonspur für Mikrofon und jedes Programm", "split_tracks"))
        self.discord_check = self._check("Discord mit aufnehmen", "discord_audio")
        col.addWidget(self.discord_check)
        col.addWidget(self._hint("Nimm andere nur auf, wenn alle vorher einverstanden sind (§ 201 StGB). Ist Discord aus, fehlt es im ganzen "
                                 "Clip. Das gilt für die Discord-App, nicht für Discord im Browser."))
        col.addWidget(self._check("Tonspuren zusätzlich als WAV-Dateien speichern", "tracks_as_files"))
        col.addWidget(self._hint("Spur 1 enthält immer alles zusammen, damit der Clip überall normal abspielbar ist. "
                                 "Die einzelnen Spuren kannst du unter „Clips“ beim Schneiden wählen. Die WAV-Dateien "
                                 "brauchst du nur für fremde Schnittprogramme, die nur eine Spur anzeigen."))
        col.addWidget(self._hint("Welche Spuren gerade aufgenommen werden, siehst du auf der Seite „Live“."))
        col.addStretch(1)
        return page

    def _update_tracks(self):
        """Zeigt live, welche Spuren gerade aufgenommen werden."""
        audio, want = self.a.core.audio, {}
        if self.cfg["system_audio"] or self.cfg["mic_mode"] != "off":
            mic = audio.gate.level if audio.gate.open and audio.mic_ok else -90.0
            pc = audio.system_level if self.cfg["system_audio"] else -90.0
            want["Alles zusammen"] = max(mic, pc)
            if self.cfg["split_tracks"]:
                if self.cfg["mic_mode"] != "off":
                    want["Mikrofon"] = mic
                if self.cfg["system_audio"]:
                    for t in audio.apps.snapshot():
                        if not t.failed and audio.apps.allowed(t.name):
                            want[t.name] = max(want.get(t.name, -90.0), t.level)
        if list(want) != list(self.track_rows):
            for w, _ in self.track_rows.values():
                self.track_box.removeWidget(w)
                w.deleteLater()
            self.track_rows = {}
            for i, name in enumerate(want, 1):
                w = QWidget()
                line = QHBoxLayout(w)
                line.setContentsMargins(0, 0, 0, 0)
                lab = QLabel(f"{i}   {name}")
                lab.setFixedWidth(220)
                bar = LevelBar()
                line.addWidget(lab)
                line.addWidget(bar, 1)
                self.track_box.addWidget(w)
                self.track_rows[name] = (w, bar)
        for name, level in want.items():
            bar = self.track_rows[name][1]
            bar.db, bar.open = max(level, bar.db - 2), True
            bar.update()

    def _tab_audio(self):
        page, form = self._page()
        form.addRow("Mikrofon", self._combo("mic_mode", [("Aus", "off"), ("Immer an", "always"),
                                                         ("Sprachaktivierung", "vad")]))
        self.mics = QComboBox()
        self.mics.activated.connect(lambda _: self.a.change("mic_device", self.mics.currentData()))
        self._mic_names = None
        form.addRow("Gerät", self.mics)
        form.addRow("Lautstärke", self._slider("mic_volume", 0, 300, lambda v: f"{v} %", 5))
        form.addRow("Hintergrundgeräusche", self._combo("noise", [
            ("Nicht unterdrücken", "Aus"), ("Unterdrücken", "Normal"), ("Stark unterdrücken", "Stark")]))
        auto = self._check("Sprache automatisch erkennen", "vad_auto")
        form.addRow("Empfindlichkeit", auto)
        thr = self._slider("vad_threshold", -80, 0, lambda v: f"{v} dB")
        thr.slider.setEnabled(not self.cfg["vad_auto"])
        auto.toggled.connect(lambda v: thr.slider.setEnabled(not v))
        form.addRow("", thr)
        self.level = LevelBar()
        form.addRow("Pegel", self.level)
        self.mic_state = QLabel()
        self.mic_state.setObjectName("dim")
        form.addRow("", self.mic_state)
        form.addRow("Nachlaufzeit", self._slider("vad_hang_ms", 0, 2000, lambda v: f"{v} ms", 50))
        self.test = QPushButton("Mikrofon testen (4 Sekunden)")
        self.test.clicked.connect(self._mic_test)
        self.a.bridge.test_done.connect(self._test_done)
        self.a.bridge.test_played.connect(self._test_reset)
        form.addRow("", self.test)
        return page

    def _tab_games(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 18, 20, 18)
        col.setSpacing(12)
        col.addWidget(self._check("Für jedes Spiel einen eigenen Unterordner anlegen", "game_folders"))
        col.addWidget(self._hint("Wird ein Spiel falsch benannt, trage hier die .exe und den richtigen Namen ein. "
                                 "Bleibt der Name leer, zählt das Programm nicht als Spiel."))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Programm (.exe)", "Ordnername"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        for exe, name in self.cfg["game_map"].items():
            self._add_row(exe, name)
        self.table.itemChanged.connect(lambda _: self._save_map())
        col.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.setSpacing(10)
        add, rem = QPushButton("Programm auswählen"), QPushButton("Entfernen")
        add.clicked.connect(self._add_game)
        rem.clicked.connect(self._remove_game)
        row.addWidget(add)
        row.addWidget(rem)
        row.addStretch(1)
        col.addLayout(row)
        return page

    # ---------- Aktionen ----------
    def fill_monitors(self):
        self.monitors.clear()
        for m in win.list_monitors():
            main = ", Hauptbildschirm" if m.primary else ""
            self.monitors.addItem(f"Bildschirm {m.index}: {m.name} ({m.w} × {m.h}{main})", m.device)
        i = self.monitors.findData(self.cfg["monitor"])
        if i < 0:
            i = next((k for k, m in enumerate(win.list_monitors()) if m.primary), 0)
        self.monitors.setCurrentIndex(i)

    def _hotkey_changed(self, value, key, button):
        other = self.cfg["marker_key" if key == "hotkey" else "hotkey"]
        if (other["vk"], other["mods"]) == (value["vk"], value["mods"]):
            QTimer.singleShot(0, lambda: self.a.show_message("Taste", "Diese Taste ist schon für die andere Funktion belegt."))
            return
        self.a.change(key, value)
        button.text0 = value["name"]

    def _pick_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Clip-Ordner auswählen", self.cfg["output_dir"])
        if path:
            path = os.path.normpath(path)
            self.folder.setText(path)
            self.a.change("output_dir", path)

    def _add_row(self, exe, name):
        self.table.blockSignals(True)
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(exe))
        self.table.setItem(r, 1, QTableWidgetItem(name))
        self.table.blockSignals(False)

    def _add_game(self):
        path, _ = QFileDialog.getOpenFileName(self, "Programm auswählen", "", "Programme (*.exe)")
        if path:
            exe = os.path.basename(path)
            self._add_row(exe, os.path.splitext(exe)[0])
            self._save_map()

    def _remove_game(self):
        for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(r)
        self._save_map()

    def _save_map(self):
        rows = {}
        for r in range(self.table.rowCount()):
            exe = self.table.item(r, 0).text().strip()
            if exe:
                rows[exe] = self.table.item(r, 1).text().strip()
        self.a.change("game_map", rows)

    def _mic_test(self):
        self.test.setEnabled(False)
        self.test.setText("Sprich jetzt …")
        threading.Thread(target=lambda: self.a.bridge.test_done.emit(self.a.core.audio.mic_test()),
                         daemon=True).start()

    def _test_done(self, path):
        if not path:
            self.test.setText("Kein Ton vom Mikrofon")
            QTimer.singleShot(2500, self._test_reset)
            return
        self.test.setText("Wiedergabe …")

        def play():
            play_sound(path, wait=True)
            try:
                os.remove(path)
            except OSError:
                pass
            self.a.bridge.test_played.emit()
        threading.Thread(target=play, daemon=True).start()

    def _test_reset(self):
        self.test.setText("Mikrofon testen (4 Sekunden)")
        self.test.setEnabled(True)

    def set_state(self, state):
        color = GOLD if state == "Aufnahme läuft" else DIM
        self.state_label.setText(f"<span style='color:{color}'>●</span>&nbsp; {state}")
        self.toggle.setText("Aufnahme stoppen" if self.a.core.wanted else "Aufnahme starten")
        self.encoder.setText(LABELS.get(self.a.core.encoder, "–"))

    def _tick(self):
        if not self.isVisible() or self.isMinimized():
            return
        self._ticks += 1
        page = self.pages.currentIndex()
        if page == 0:
            self._update_tracks()
            if self._ticks % 2 == 0:                       # Vorschau mit 10 Bildern pro Sekunde
                self._update_live()
        if page != 2:
            return
        audio = self.a.core.audio
        gate = audio.gate
        self.level.db = max(gate.level, self.level.db - 3)
        self.level.open = gate.open and audio.mic_ok
        self.level.threshold = None if self.cfg["vad_auto"] else self.cfg["vad_threshold"]
        self.level.update()
        self.mic_state.setText("Mikrofon ist aus" if self.cfg["mic_mode"] == "off" else
                               "Kein Mikrofon verfügbar" if not audio.mic_ok else
                               "Mikrofon offen: Man hört dich" if gate.open else "Mikrofon stumm")
        if self._mic_names != audio.devices:
            self._mic_names = list(audio.devices)
            self.mics.clear()
            self.mics.addItem("Windows-Standardgerät", "")
            for name in self._mic_names:
                self.mics.addItem(name, name)
            wanted = self.cfg["mic_device"]
            if wanted and self.mics.findData(wanted) < 0:
                self.mics.addItem(f"{wanted} (nicht angeschlossen)", wanted)
            self.mics.setCurrentIndex(max(0, self.mics.findData(wanted)))

    def closeEvent(self, e):
        e.ignore()
        self.editor.suspend()
        self.hide()
        self.a.closed_to_tray()


class SpdlyApp:
    RESTART = {"resolution", "fps", "quality"}
    AUDIO = {"system_audio", "mic_mode", "mic_device"}

    def __init__(self, qt, cfg):
        self.qt, self.cfg = qt, cfg
        qt.setStyleSheet(STYLE)
        qt.setWindowIcon(app_icon())
        qt.setQuitOnLastWindowClosed(False)
        if not cfg["output_dir"]:
            videos = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
            cfg.set("output_dir", os.path.normpath(os.path.join(videos or os.path.expanduser("~"), "Clips")))
        self.bridge = b = Bridge()
        self.core = Core(cfg, b.message.emit, b.state.emit, b.saved.emit, b.marked.emit)
        self.update, self._updating = None, False
        self._told_tray = False
        self._overlays = []
        self._last_clip = None
        self.window = MainWindow(self)
        b.message.connect(self._message)
        b.state.connect(self._state)
        b.saved.connect(self._saved)
        b.hotkey.connect(self.core.save_clip, Qt.ConnectionType.DirectConnection)
        b.marker.connect(self.core.mark, Qt.ConnectionType.DirectConnection)
        b.marked.connect(self._marked)
        b.update_found.connect(self._update_found)
        b.update_ready.connect(self._update_ready)
        b.update_progress.connect(self._update_progress)
        self.tray = QSystemTrayIcon(app_icon())
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        head = QAction(APP_NAME, menu)
        head.setEnabled(False)
        self.act_toggle = QAction("Aufnahme starten", menu)
        self.act_toggle.triggered.connect(self.toggle)
        menu.addAction(head)
        menu.addSeparator()
        menu.addAction(self.act_toggle)
        for text, fn in (("Clip speichern", self.core.save_clip), (f"{APP_NAME} öffnen", self.show),
                         ("Clips ansehen", lambda: (self.window.go(1), self.show())),
                         ("Clip-Ordner öffnen", self.open_folder), (f"Über {APP_NAME}", self.about),
                         ("Beenden", self.quit)):
            act = QAction(text, menu)
            act.triggered.connect(lambda _=False, f=fn: f())
            menu.addAction(act)
        self.menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda r: self.show() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.messageClicked.connect(lambda: (self.window.go(1), self.show()))
        self.tray.show()
        self.hk, self.hk_mark = win.Hotkey(b.hotkey.emit), win.Hotkey(b.marker.emit)
        self.register_hotkey()
        if win.get_autostart() and cfg["notice"] >= NOTICE:
            self.apply_autostart()                         # nur Pfad nach einem Wechsel der Variante anpassen
        for sig in (qt.screenAdded, qt.screenRemoved):
            sig.connect(lambda _: QTimer.singleShot(500, self.window.fill_monitors))
        self.core.start()
        if cfg["last_version"] != VERSION:
            if cfg["last_version"] or cfg["notice"]:       # 2.3.0 und älter merkten sich die Version nicht
                QTimer.singleShot(2500, self._show_updated)
            try:
                cfg.set("last_version", VERSION)
            except OSError:
                pass
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.check_updates)
        self.update_timer.start(30 * 60 * 1000)
        QTimer.singleShot(20000, self.check_updates)

    def show_notice(self):
        """Fragt einmal nach Discord und Updates. Bis dahin bleibt Discord aus der Aufnahme heraus."""
        if self.cfg["notice"] >= NOTICE:
            return
        d = Notice(self.window, self.cfg)
        if d.exec() != QDialog.DialogCode.Accepted:
            return                                         # nächster Start fragt erneut
        self.window.discord_check.setChecked(d.with_.isChecked())
        self.window.auto_update.setChecked(d.updates.isChecked())
        self.window.autostart.setChecked(d.autostart.isChecked())
        self.change("notice", NOTICE)
        self.apply_autostart()

    # ---------- Updates ----------
    def _show_updated(self):
        self.window.update_text.setText(f"Version {VERSION}, gerade aktualisiert.")
        self._message("Update installiert", f"Auf Version {VERSION} aktualisiert.")

    def check_updates(self, manual=False):
        if self._updating:
            return
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        repo = self.cfg["update_repo"] if manual or self.cfg["auto_update"] else ""
        if manual:
            self.window.update_check.setEnabled(False)
            self.window.update_text.setText("Suche läuft …")
        threading.Thread(target=lambda: self.bridge.update_found.emit(*updater.find(folder, repo), manual),
                         daemon=True).start()

    def _update_found(self, update, error, manual):
        w = self.window
        self.update = update
        w.update_check.setEnabled(True)
        w.update_button.setVisible(update is not None)
        if update:
            w.update_button.setText(f"Update auf {update.version}")
            w.update_text.setText(f"Version {VERSION}. Neu: {update.version}, gefunden über {update.source}.")
        elif manual:
            w.update_text.setText(error or f"Version {VERSION} ist aktuell. Eine neue Version im Downloads-Ordner "
                                           "wird automatisch erkannt.")

    def offer_update(self):
        u = self.update
        if not u or self._updating:
            return
        box = QMessageBox(self.window)
        box.setWindowTitle(f"{APP_NAME}: Update")
        box.setText(f"Version {u.version} jetzt installieren?")
        box.setInformativeText(f"Quelle: {u.path or u.url}\n\n{APP_NAME} wird dabei beendet und danach neu gestartet. "
                               "Einstellungen und Clips bleiben erhalten.\n\n"
                               "Installiere nur Updates, deren Herkunft du kennst.")
        yes = box.addButton("Installieren", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Später", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not yes:
            return
        self._updating = True
        self.window.update_button.setEnabled(False)
        self.window.update_button.setText("Wird vorbereitet …")
        self._progress = d = QDialog(self.window)
        d.setWindowTitle(f"{APP_NAME}: Update")
        d.setMinimumWidth(420)
        col = QVBoxLayout(d)
        col.setContentsMargins(26, 22, 26, 22)
        col.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(QPixmap(str(ASSETS / "spdly-logo-512.png")).scaled(
            72, 72, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._progress_text = QLabel(f"Version {u.version} wird geladen")
        self._progress_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._progress_text.setWordWrap(True)
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 1000)
        self._progress_bar.setTextVisible(False)
        for w in (logo, self._progress_text, self._progress_bar):
            col.addWidget(w)
        d.show()

        def work():
            try:
                self.bridge.update_ready.emit(updater.prepare(u, self.bridge.update_progress.emit), None)
            except Exception as e:
                self.bridge.update_ready.emit(None, e)
        threading.Thread(target=work, daemon=True).start()

    def _update_progress(self, value):
        self._progress_bar.setValue(int(value * 1000))
        self._progress_text.setText(f"Version {self.update.version} wird geladen: {int(value * 100)} %")

    def _update_ready(self, path, error):
        if not error:
            try:
                updater.install(path)     # beendet und ersetzt SpdlyClips
                self.window.update_button.setText("Wird installiert …")
                self._progress_bar.setValue(1000)
                self._progress_text.setText("Wird installiert. SpdlyClips startet gleich neu.")
                self._progress_bar.setRange(0, 0)
                self._status_timer = QTimer()
                self._status_timer.timeout.connect(self._update_status)
                self._status_timer.start(500)
                self._waited = 0
                return
            except OSError as e:
                error = e
        self._update_failed(error)

    def _update_status(self):
        """Zeigt den Stand der Installation. Kommt lange nichts Neues, wurde sie abgebrochen oder blockiert."""
        text = updater.status()
        if text.startswith("FEHLER"):
            self._update_failed(text)
            return
        if text and text != self._progress_text.text():
            self._progress_text.setText(text)
            self._waited = 0
        self._waited += 1
        if self._waited > (1800 if text else 360):         # 15 Minuten mit, 3 Minuten ohne Meldungen
            self._update_stuck()

    def _update_stuck(self):
        self._update_failed("Die Installation wurde nicht gestartet. Vielleicht hat Windows sie blockiert.")

    def _update_failed(self, error):
        if getattr(self, "_status_timer", None):
            self._status_timer.stop()
        self._progress.close()
        self._updating = False
        self.window.update_button.setEnabled(True)
        self.window.update_button.setText(f"Update auf {self.update.version}")
        self.show_message("Update", f"Das Update hat nicht geklappt: {error}")

    def _marked(self):
        if self.cfg["notify"]:
            self.tray.showMessage(f"{APP_NAME}: Moment markiert", "Die Marke landet im nächsten Clip.", app_icon(), 1500)

    def change(self, key, value):
        if value is None or self.cfg[key] == value:
            return
        try:
            self.cfg.set(key, value)
        except OSError as e:
            self._message("Einstellungen", f"Konnte nicht gespeichert werden: {e}")
        if key == "output_dir":
            self.window.gallery.refresh()
        if key in self.RESTART:
            self.core.restart()
        elif key in self.AUDIO:
            self.core.audio.restart()
        elif key == "autostart":
            self.apply_autostart()

    def apply_autostart(self):
        try:
            win.set_autostart(self.cfg["autostart"])
        except OSError as e:
            self._message("Autostart", f"Konnte nicht geändert werden: {e}")

    def register_hotkey(self):
        for key, handler in (("hotkey", self.hk), ("marker_key", self.hk_mark)):
            hk = self.cfg[key]
            if handler.register(hk["vk"], hk["mods"]):
                continue
            self._message("Taste ist belegt", f"{hk['name']} wird schon von einem anderen Programm benutzt. "
                                              "Wähle in den Einstellungen eine andere Taste.")

    def hotkey_capture(self, active):
        if active:
            self.hk.unregister()
            self.hk_mark.unregister()
        else:
            self.register_hotkey()

    def toggle(self):
        self.core.stop() if self.core.wanted else self.core.start()
        self._state(self.core.state)

    def show(self):
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def open_folder(self):
        folder = Path(self.cfg["output_dir"])
        try:
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(folder)
        except (OSError, AttributeError) as e:
            self._message("Clip-Ordner", f"Der Ordner konnte nicht geöffnet werden: {e}")

    def identify(self):
        screens = {(s.geometry().x(), s.geometry().y()): s for s in self.qt.screens()}
        for m in win.list_monitors():
            s = screens.get((m.x, m.y))
            if not s:
                continue
            lab = QLabel(str(m.index))
            lab.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                               Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
            lab.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setStyleSheet(f"background:{BG}; color:{GOLD}; font-size:110pt; font-weight:700; "
                              f"border:3px solid {GOLD};")
            lab.resize(260, 260)
            lab.move(s.geometry().center() - lab.rect().center())
            lab.show()
            self._overlays.append(lab)
        QTimer.singleShot(2500, self._clear_overlays)

    def _clear_overlays(self):
        for w in self._overlays:
            w.close()
            w.deleteLater()
        self._overlays.clear()

    def about(self):
        d = QDialog(self.window if self.window.isVisible() else None)
        d.setWindowTitle(f"Über {APP_NAME}")
        d.setWindowIcon(app_icon())
        col = QVBoxLayout(d)
        col.setContentsMargins(32, 26, 32, 22)
        logo = QLabel()
        logo.setPixmap(QPixmap(str(ASSETS / "spdly-logo-512.png")).scaled(
            128, 128, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        title = QLabel(APP_NAME)
        title.setObjectName("title")
        for w in (logo, title, QLabel(f"Version {VERSION}"), QLabel(f"Autor: {AUTHOR}"),
                  QLabel("Dieses Programm wurde mit KI generiert.")):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(w)
        lic = QPushButton("Lizenzen und Hinweise")
        lic.clicked.connect(self.licenses)
        ok = QPushButton("Schließen")
        ok.clicked.connect(d.accept)
        col.addSpacing(10)
        col.addWidget(lic)
        col.addWidget(ok)
        self._about = d
        d.show()
        d.raise_()

    def licenses(self):
        d = QDialog(self._about)
        d.setWindowTitle(f"{APP_NAME}: Lizenzen und Hinweise")
        d.resize(680, 520)
        col = QVBoxLayout(d)
        view = QPlainTextEdit(THIRD_PARTY.read_text("utf-8"))
        view.setReadOnly(True)
        view.setStyleSheet(f"background: {BG}; border: 1px solid {LINE}; font-family: Consolas, monospace;")
        col.addWidget(view)
        d.exec()

    def closed_to_tray(self):
        if not self._told_tray:
            self._told_tray = True
            self.tray.showMessage(APP_NAME, "SpdlyClips läuft im Infobereich weiter. Beenden kannst du es dort mit "
                                            "Rechtsklick auf das Logo.", app_icon(), 4000)

    def _state(self, state):
        self.window.set_state(state)
        self.act_toggle.setText("Aufnahme stoppen" if self.core.wanted else "Aufnahme starten")
        self.tray.setToolTip(f"{APP_NAME}: {state}")

    def show_message(self, title, text):
        box = QMessageBox(self.window)
        box.setWindowTitle(f"{APP_NAME}: {title}")
        box.setText(text)
        box.exec()

    def _message(self, title, text):
        self.tray.showMessage(f"{APP_NAME}: {title}", text, app_icon(), 6000)

    def _saved(self, path, length):
        self.window.gallery.refresh()
        if self.cfg["sound"]:
            play_sound(ASSETS / "gespeichert.wav")
        if self.cfg["notify"]:
            p = Path(path)
            sec = f"{length:.1f}".replace(".", ",").removesuffix(",0")
            self.tray.showMessage(f"{APP_NAME}: Clip gespeichert", f"{p.parent.name}\\{p.name} ({sec} Sek.)",
                                  app_icon(), 3000)

    def uninstall(self):
        box = QMessageBox(self.window)
        box.setWindowTitle(f"{APP_NAME} deinstallieren")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(f"{APP_NAME} wirklich deinstallieren?")
        box.setInformativeText("Entfernt werden das Programm, deine Einstellungen, der Puffer und der Autostart.\n\n"
                               f"Deine Clips bleiben erhalten:\n{self.cfg['output_dir']}\n\n"
                               "Eigene Dateien im Programmordner bleiben auch erhalten.")
        yes = box.addButton("Deinstallieren", QMessageBox.ButtonRole.DestructiveRole)
        no = box.addButton("Abbrechen", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(no)
        box.setEscapeButton(no)
        box.exec()
        if box.clickedButton() is not yes:
            return
        from . import uninstall
        try:
            uninstall.remove_entries()
            uninstall.launch(self.cfg["output_dir"])
        except OSError as e:
            self._message("Deinstallation", f"Das hat nicht geklappt: {e}")
            return
        self.quit()

    def quit(self):
        self.hk.unregister()
        self.hk_mark.unregister()
        self.window.gallery.cancel = True
        self.tray.hide()
        self.window.hide()
        self.window.editor.shutdown()
        self.core.quit()
        self.qt.quit()


def server_name():
    import getpass
    import hashlib
    return "SpdlyClips-" + hashlib.sha1(getpass.getuser().encode("utf-8")).hexdigest()[:12]


def send(command):
    """Schickt einen Befehl an das laufende SpdlyClips. False, wenn keins läuft."""
    from PySide6.QtNetwork import QLocalSocket
    sock = QLocalSocket()
    sock.connectToServer(server_name())
    if not sock.waitForConnected(500):
        return False
    sock.write(command.encode())
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def run(cfg):
    qt = QApplication.instance() or QApplication(sys.argv)
    from PySide6.QtCore import QLockFile
    from PySide6.QtNetwork import QLocalServer
    from .config import cache_dir
    command = "deinstallieren" if "--deinstallieren" in sys.argv else "beenden" if "--beenden" in sys.argv else "zeigen"
    cache_dir().mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(cache_dir() / "spdly.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(200):
        if "--minimiert" not in sys.argv:
            send(command)                                  # läuft schon: vorhandenes Fenster zeigen
        return 0
    if command == "beenden":
        return 0
    shutil.rmtree(cache_dir() / "Schnitt", ignore_errors=True)      # Reste nach einem Absturz
    QTimer.singleShot(90000, lambda: app._updating or updater.clean())
    app = SpdlyApp(qt, cfg)
    server = QLocalServer()
    QLocalServer.removeServer(server_name())
    server.listen(server_name())

    def handle(text):
        if text == "beenden":
            app.quit()
        else:
            app.show()
            if text == "deinstallieren":
                app.uninstall()

    def incoming():
        sock = server.nextPendingConnection()
        if sock.waitForReadyRead(1000):
            text = bytes(sock.readAll()).decode("utf-8", "ignore")
            QTimer.singleShot(0, lambda: handle(text))
        sock.close()
    server.newConnection.connect(incoming)
    if "--minimiert" not in sys.argv or cfg["notice"] < NOTICE:
        app.show()
    if command != "deinstallieren":
        QTimer.singleShot(400, app.show_notice)
    if command == "deinstallieren":
        QTimer.singleShot(300, app.uninstall)
    code = qt.exec()
    server.close()
    lock.unlock()
    return code
