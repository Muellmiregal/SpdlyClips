# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Neue Versionen finden (Downloads-Ordner, optional GitHub) und nach Bestätigung installieren."""
import hashlib
import json
import re
import shutil
import subprocess
import urllib.request
from collections import namedtuple
from pathlib import Path

from . import APP_NAME, VERSION, win
from .config import cache_dir

Update = namedtuple("Update", "version source path url digest")
MAX_SIZE = 600 << 20
SILENT = "/SILENT /SUPPRESSMSGBOXES /NORESTART"


def parse(text):
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def setup_version(path):
    """Version eines SpdlyClips-Setups oder None, wenn es keins ist."""
    try:
        if win.product_name(str(path)) != APP_NAME:
            return None
        return parse(win.product_name(str(path), "ProductVersion"))
    except (OSError, NameError):
        return None


def find_local(folder):
    best = None
    try:
        files = list(Path(folder).glob("SpdlyClips-Setup*.exe"))
    except OSError:
        return None
    for f in files:
        v = setup_version(f)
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
                  if re.fullmatch(r"SpdlyClips-Setup.*\.exe", a.get("name", ""))), None)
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


def prepare(update, on_progress=lambda v: None):
    """Lädt und prüft das Setup. Liefert den Pfad."""
    if update.path is not None:
        if setup_version(update.path) != parse(update.version):
            raise OSError("Die Datei im Downloads-Ordner hat sich geändert.")
        return update.path
    if not (update.digest or "").startswith("sha256:"):
        raise OSError("GitHub liefert keine Prüfsumme. Das Update wurde nicht installiert.")
    clean()
    folder = cache_dir() / "Update"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"SpdlyClips-Setup-{update.version}.exe"
    sha, size = hashlib.sha256(), 0
    req = urllib.request.Request(update.url, headers={"User-Agent": "SpdlyClips"})
    with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while chunk := r.read(1 << 18):
            size += len(chunk)
            if size > MAX_SIZE:
                raise OSError("Die Datei ist zu groß.")
            sha.update(chunk)
            f.write(chunk)
            if total:
                on_progress(size / total)
    if update.digest != f"sha256:{sha.hexdigest()}":
        path.unlink(missing_ok=True)
        raise OSError("Die Prüfsumme stimmt nicht. Das Update wurde nicht installiert.")
    return path


def install(path, local):
    """Startet das Setup ohne Konsole. Es beendet SpdlyClips, ersetzt es und startet es neu."""
    if local:
        win.shell_run(path, SILENT)
    else:
        subprocess.Popen(f'"{path}" {SILENT}', cwd=path.parent, creationflags=0x08000000)


def clean():
    shutil.rmtree(cache_dir() / "Update", ignore_errors=True)
