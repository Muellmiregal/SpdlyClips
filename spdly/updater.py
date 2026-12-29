# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Neue Versionen finden (Downloads-Ordner, optional GitHub) und nach Bestätigung installieren."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile
from collections import namedtuple
from pathlib import Path

from . import VERSION
from .config import cache_dir

Update = namedtuple("Update", "version source path url digest")
MAX_ZIP = 200 << 20


def parse(text):
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def zip_version(path):
    """Version einer SpdlyClips-ZIP oder None, wenn es keine ist."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if not {"SpdlyClips/Installieren.bat", "SpdlyClips/installieren.py"} <= names:
                return None
            text = z.read("SpdlyClips/spdly/__init__.py").decode("utf-8")
        return parse(re.search(r'VERSION = "([^"]+)"', text).group(1))
    except (OSError, KeyError, AttributeError, ValueError, zipfile.BadZipFile):
        return None


def find_local(folder):
    best = None
    try:
        files = list(Path(folder).glob("SpdlyClips*.zip"))
    except OSError:
        return None
    for f in files:
        v = zip_version(f)
        if v and v > parse(VERSION) and (best is None or v > best[0]):
            best = (v, f)
    return Update(".".join(map(str, best[0])), "Downloads-Ordner", best[1], None, None) if best else None


def find_online(repo):
    """Neueste Veröffentlichung eines öffentlichen GitHub-Projekts („name/projekt“)."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo or ""):
        return None
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                 headers={"User-Agent": "SpdlyClips", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.load(r)
    v = parse(data.get("tag_name"))
    asset = next((a for a in data.get("assets", [])
                  if re.fullmatch(r"SpdlyClips.*\.zip", a.get("name", ""))), None)
    if not v or v <= parse(VERSION) or not asset:
        return None
    url = asset["browser_download_url"]
    if not url.startswith(f"https://github.com/{repo}/"):
        return None
    return Update(".".join(map(str, v)), f"GitHub ({repo})", None, url, asset.get("digest"))


def find(folder, repo):
    """Neuestes Update aus beiden Quellen. Zweiter Wert: Fehlertext der Online-Suche."""
    local, online, error = find_local(folder), None, ""
    try:
        online = find_online(repo)
    except Exception as e:
        error = f"GitHub ist nicht erreichbar oder das Projekt hat keine Veröffentlichung ({e})."
    found = [u for u in (local, online) if u]
    return max(found, key=lambda u: parse(u.version), default=None), error


def prepare(update):
    """Lädt und entpackt das Update. Liefert die Installationsdatei."""
    folder = cache_dir() / "Update"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    path = update.path
    if path is None:
        path = folder / "SpdlyClips.zip"
        sha, size = hashlib.sha256(), 0
        with urllib.request.urlopen(urllib.request.Request(update.url, headers={"User-Agent": "SpdlyClips"}),
                                    timeout=30) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 16):
                size += len(chunk)
                if size > MAX_ZIP:
                    raise OSError("Die Datei ist zu groß.")
                sha.update(chunk)
                f.write(chunk)
        if update.digest and update.digest != f"sha256:{sha.hexdigest()}":
            raise OSError("Die Prüfsumme stimmt nicht. Das Update wurde nicht installiert.")
    if zip_version(path) != parse(update.version):
        raise OSError("Die ZIP enthält nicht die erwartete Version.")
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist()) > 2 * MAX_ZIP:
            raise OSError("Die Datei ist zu groß.")
        z.extractall(folder)                                  # zipfile lässt keine Pfade außerhalb zu
    return folder / "SpdlyClips" / "Installieren.bat"


def install(bat):
    """Startet die Installation in einem eigenen Fenster. Sie beendet und startet SpdlyClips selbst."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI", "PYTHON", "VIRTUAL_ENV"))}
    env["SPDLY_UPDATE"] = "1"
    subprocess.Popen(["cmd.exe", "/d", "/c", str(bat)], cwd=bat.parent, env=env,
                     creationflags=0x00000010)                # neues Konsolenfenster


def clean():
    shutil.rmtree(cache_dir() / "Update", ignore_errors=True)
