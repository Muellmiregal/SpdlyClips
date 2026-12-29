# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Packt die Variante mit Python. Der Update-Knopf von 2.1.x versteht sie ebenfalls."""
import re
import subprocess
import zipfile
from pathlib import Path

version = re.search(r'VERSION = "([^"]+)"', Path("spdly/__init__.py").read_text("utf-8")).group(1)
Path("Output").mkdir(exist_ok=True)
out = Path(f"Output/SpdlyClips-{version}-mit-Python.zip")
files = subprocess.run(["git", "ls-files", "spdly", "licenses", "main.py", "requirements.txt", "installieren.py",
                        "Installieren.bat", "LIESMICH.txt", "LIZENZEN_UND_HINWEISE.txt"], capture_output=True, text=True,
                       check=True).stdout.split("\n")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in filter(None, files):
        z.write(f, f"SpdlyClips/{f}")
print(out, out.stat().st_size)
