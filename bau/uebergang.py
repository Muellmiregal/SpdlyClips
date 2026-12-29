# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Packt das Setup so ein, dass der Update-Knopf der Versionen 2.1.x es installieren kann."""
import re
import sys
import zipfile
from pathlib import Path

setup = Path(sys.argv[1])
version = re.search(r'VERSION = "([^"]+)"', Path("spdly/__init__.py").read_text("utf-8")).group(1)
bat = f'@echo off\r\nstart "" /wait "%~dp0{setup.name}" /SILENT /SUPPRESSMSGBOXES /NORESTART\r\nexit /b 0\r\n'
out = setup.with_name(f"SpdlyClips-{version}.zip")
with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
    z.write(setup, f"SpdlyClips/{setup.name}")
    z.writestr("SpdlyClips/Installieren.bat", bat)
    z.writestr("SpdlyClips/installieren.py", "# Wird seit Version 2.2 nicht mehr gebraucht\n")
    z.writestr("SpdlyClips/spdly/__init__.py", f'VERSION = "{version}"\n')
print(out, out.stat().st_size)
