# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Startmenü, Desktop und Eintrag unter „Installierte Apps“ für die Variante mit Python."""
import sys
from pathlib import Path

from . import APP_NAME, AUTHOR, VERSION, win


def register():
    root = Path(__file__).resolve().parent.parent
    program = Path(sys.executable).with_name("pythonw.exe")
    arguments, icon = f'"{root / "main.py"}"', root / "spdly" / "assets" / "spdly.ico"
    for link in win.shortcut_paths():
        win.create_shortcut(link, program, arguments, root, icon)
    win.remove_setup_entry()
    win.set_app_entry({
        "DisplayName": APP_NAME, "DisplayVersion": VERSION, "Publisher": AUTHOR, "DisplayIcon": str(icon),
        "InstallLocation": str(root), "Comments": "KI-generiert", "NoModify": 1, "NoRepair": 1,
        "UninstallString": f'"{program}" {arguments} --deinstallieren'})
