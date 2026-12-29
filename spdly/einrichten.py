# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Startmenü, Desktop und Eintrag unter „Installierte Apps“."""
import sys
from pathlib import Path

from . import APP_NAME, AUTHOR, VERSION, win


def register():
    root = Path(__file__).resolve().parent.parent
    program = Path(sys.executable).with_name("pythonw.exe")
    arguments, icon = f'"{root / "main.py"}"', root / "spdly" / "assets" / "spdly.ico"
    start, desktop = win.shortcut_paths()
    win.create_shortcut(start, program, arguments, root, icon)
    if desktop.exists() or not win.has_app_entry():        # beim Update nicht wieder anlegen, wenn gelöscht
        win.create_shortcut(desktop, program, arguments, root, icon)
    if (root / "unins000.exe").exists():                   # über das Setup installiert
        win.set_setup_version(VERSION)
        return
    win.remove_setup_entry()
    win.set_app_entry({
        "DisplayName": APP_NAME, "DisplayVersion": VERSION, "Publisher": AUTHOR, "DisplayIcon": str(icon),
        "InstallLocation": str(root), "Comments": "KI-generiert", "NoModify": 1, "NoRepair": 1,
        "UninstallString": f'"{program}" {arguments} --deinstallieren'})
