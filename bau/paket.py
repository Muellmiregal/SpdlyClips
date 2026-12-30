# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Stellt SpdlyClips mit eingebautem Python zusammen: offizielles, signiertes Python plus Bausteine, keine eigene EXE."""
import hashlib
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

PYTHON = "3.14.11"
TRIM = 1                                                  # erhöhen, wenn sich unten die Auswahl der Dateien ändert
ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "bau" / "bausteine.txt"
APP = ROOT / "paket" / "SpdlyClips"
OUT = ROOT / "Output"
CODE = ("main.py", "installieren.py", "LIESMICH.txt", "LIZENZEN_UND_HINWEISE.txt")
KEEP_QT = {"Core", "Gui", "Widgets", "Network", "Svg", "DBus", "OpenGL"}
KEEP_PLUGINS = {"platforms", "styles", "imageformats", "iconengines", "tls", "networkinformation"}

version = re.search(r'VERSION = "([^"]+)"', (ROOT / "spdly/__init__.py").read_text("utf-8")).group(1)
runtime = hashlib.sha256(f"{PYTHON}|{TRIM}|{LOCK.read_text('utf-8')}".encode()).hexdigest()[:16]


def build_runtime(folder):
    assert sys.version_info[:2] == tuple(map(int, PYTHON.split(".")[:2])), sys.version
    folder.mkdir(parents=True)
    archive = ROOT / "paket" / "python.zip"
    urllib.request.urlretrieve(f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip", archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(folder)
    archive.unlink()
    pth = next(folder.glob("python3*._pth"))
    pth.write_text(f"{pth.stem}.zip\n.\nLib\\site-packages\n", "utf-8")
    site = folder / "Lib" / "site-packages"
    names = [n for n in LOCK.read_text("utf-8").splitlines() if n and not n.startswith("#")]
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--only-binary=:all:", "--target", str(site),
                    *names], check=True)
    qt = site / "PySide6"
    for f in list(qt.iterdir()):
        name = f.name
        if f.is_dir():
            if name != "plugins":
                shutil.rmtree(f)
        elif re.match(r"Qt6?(\w+)\.(dll|pyd)$", name):
            if re.match(r"Qt6?(\w+)\.", name).group(1) not in KEEP_QT:
                f.unlink()
        elif f.suffix in (".exe", ".lib", ".pyi") or name.startswith(("opengl32sw", "pyside6qml")):
            f.unlink()
    for f in list((qt / "plugins").iterdir()):
        if f.name not in KEEP_PLUGINS:
            shutil.rmtree(f)
    shutil.rmtree(site / "bin", ignore_errors=True)
    for pattern in ("**/__pycache__", "**/tests"):
        for f in list(site.glob(pattern)):
            shutil.rmtree(f, ignore_errors=True)
    (folder / "laufzeit.txt").write_text(runtime, "utf-8")


def pack(target, files):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:
            z.write(f, f"SpdlyClips/{f.relative_to(APP).as_posix()}")
    print(target.name, target.stat().st_size)


shutil.rmtree(APP.parent, ignore_errors=True)
OUT.mkdir(exist_ok=True)
APP.mkdir(parents=True)
for name in CODE:
    shutil.copyfile(ROOT / name, APP / name)
shutil.copyfile(ROOT / "Installieren.bat", APP / "Installieren.bat")
for name in ("spdly", "licenses"):
    shutil.copytree(ROOT / name, APP / name, ignore=shutil.ignore_patterns("__pycache__"))
(APP / "laufzeit.txt").write_text(runtime, "utf-8")
code = sorted(f for f in APP.rglob("*") if f.is_file() and f.name != "Installieren.bat")
if "--nur-code" not in sys.argv:
    build_runtime(APP / "python")
    everything = sorted(f for f in APP.rglob("*") if f.is_file())
    print("Größe entpackt:", sum(f.stat().st_size for f in everything) // 1_000_000, "MB,", len(everything), "Dateien")
    pack(OUT / f"SpdlyClips-{version}.zip", everything)
# Dieser Name darf nicht mit „SpdlyClips“ beginnen, sonst laden Versionen bis 2.2.1 die falsche Datei
pack(OUT / f"Update-SpdlyClips-{version}.zip", code)
