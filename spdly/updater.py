# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Neue Versionen finden (Downloads-Ordner, optional GitHub) und nach Bestätigung installieren."""
import hashlib
import json
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from collections import namedtuple
from pathlib import Path

from . import VERSION
from .config import cache_dir

ROOT = Path(__file__).resolve().parent.parent
Update = namedtuple("Update", "version source path url digest full")      # full: (Adresse, Prüfsumme) des ganzen Pakets
MAX_SIZE = 600 << 20


def parse(text):
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def zip_info(path):
    """(Version, Laufzeit, Python dabei?) eines SpdlyClips-Pakets oder None."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            text = z.read("SpdlyClips/spdly/__init__.py").decode("utf-8")
            runtime = z.read("SpdlyClips/laufzeit.txt").decode("utf-8").strip()
            z.getinfo("SpdlyClips/installieren.py")
        return parse(re.search(r'VERSION = "([^"]+)"', text).group(1)), runtime, "SpdlyClips/python/pythonw.exe" in names
    except (OSError, KeyError, AttributeError, ValueError, zipfile.BadZipFile):
        return None


def current_runtime():
    try:
        return (ROOT / "python" / "laufzeit.txt").read_text("utf-8").strip()
    except OSError:
        return ""


def usable(info):
    """Ein kleines Update passt nur zur selben Laufzeit, das ganze Paket immer."""
    return info[2] or info[1] == current_runtime()


def find_local(folder):
    best = None
    try:
        files = [*Path(folder).glob("SpdlyClips*.zip"), *Path(folder).glob("Update-SpdlyClips*.zip")]
    except OSError:
        return None
    for f in files:
        info = zip_info(f)
        if info and usable(info) and info[0] > parse(VERSION) and (best is None or info[0] > best[0]):
            best = (info[0], f)
    return Update(".".join(map(str, best[0])), "Downloads-Ordner", best[1], None, None, None) if best else None


def open_url(req, timeout):
    """Öffnet eine Adresse mit geprüftem Zertifikat.

    Manche PCs haben abgelaufene Stammzertifikate in Windows, über die Python stolpert. Dann wird mit der
    mitgelieferten Mozilla-Liste erneut geprüft. Ohne gültiges Zertifikat gibt es nie eine Verbindung.
    """
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.URLError as e:
        if not isinstance(e.reason, ssl.SSLCertVerificationError):
            raise
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)          # prüft Zertifikat und Namen
    context.load_verify_locations(cafile=str(ROOT / "spdly" / "assets" / "cacert.pem"))
    return urllib.request.urlopen(req, timeout=timeout, context=context)


def explain(error):
    """Verständlicher Text zu einem Verbindungsfehler."""
    if isinstance(error, urllib.error.HTTPError):
        return "Auf GitHub wurde keine Veröffentlichung gefunden." if error.code == 404 else \
            "GitHub nimmt gerade keine Anfragen an. Versuche es später noch einmal."
    if isinstance(getattr(error, "reason", None), ssl.SSLCertVerificationError):
        return ("Die sichere Verbindung zu GitHub ließ sich nicht prüfen. Stimmen Datum und Uhrzeit deines PCs? "
                "Auch ein Virenscanner kann die Ursache sein.")
    if isinstance(error, (urllib.error.URLError, TimeoutError)):
        return "GitHub ist nicht erreichbar. Prüfe deine Internetverbindung."
    return f"Die Update-Suche hat nicht geklappt ({error})."


def find_online(repo):
    """Neueste Veröffentlichung eines öffentlichen GitHub-Projekts („name/projekt“)."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo or ""):
        return None
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                 headers={"User-Agent": "SpdlyClips", "Accept": "application/vnd.github+json"})
    with open_url(req, 10) as r:
        data = json.load(r)
    v = parse(data.get("tag_name"))
    if not v or v <= parse(VERSION):
        return None

    def asset(pattern):
        a = next((a for a in data.get("assets", []) if re.fullmatch(pattern, a.get("name", ""))), None)
        return (a["browser_download_url"], a.get("digest")) if a and a["browser_download_url"].startswith(
            f"https://github.com/{repo}/") else None
    small, full = asset(r"Update-SpdlyClips-[\d.]+\.zip"), asset(r"SpdlyClips-[\d.]+\.zip")
    if not small or not full:
        return None                                       # wird noch gebaut
    return Update(".".join(map(str, v)), f"GitHub ({repo})", None, *small, full)


def find(folder, repo):
    """Neuestes Update aus beiden Quellen. Zweiter Wert: Fehlertext der Online-Suche."""
    local, online, error = find_local(folder), None, ""
    try:
        online = find_online(repo)
    except Exception as e:
        error = explain(e)
    found = [u for u in (local, online) if u]
    return max(found, key=lambda u: parse(u.version), default=None), error


def _download(url, digest, path, on_progress):
    if not (digest or "").startswith("sha256:"):
        raise OSError("GitHub liefert keine Prüfsumme. Das Update wurde nicht installiert.")
    sha, size = hashlib.sha256(), 0
    req = urllib.request.Request(url, headers={"User-Agent": "SpdlyClips"})
    with open_url(req, 30) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while chunk := r.read(1 << 18):
            size += len(chunk)
            if size > MAX_SIZE:
                raise OSError("Die Datei ist zu groß.")
            sha.update(chunk)
            f.write(chunk)
            if total:
                on_progress(size / total)
    if digest != f"sha256:{sha.hexdigest()}":
        path.unlink(missing_ok=True)
        raise OSError("Die Prüfsumme stimmt nicht. Das Update wurde nicht installiert.")


def prepare(update, on_progress=lambda v: None):
    """Lädt und prüft das Update. Meist reicht der kleine Programmcode, sonst kommt das ganze Paket."""
    path = update.path
    if path is None:
        clean()
        path = cache_dir() / "Update" / "SpdlyClips.zip"
        path.parent.mkdir(parents=True, exist_ok=True)
        _download(update.url, update.digest, path, on_progress)
        info = zip_info(path)
        if info and not usable(info):
            _download(*update.full, path, on_progress)
    info = zip_info(path)
    if not info or info[0] != parse(update.version) or not usable(info):
        raise OSError("Das Paket enthält nicht die erwartete Version.")
    return path


def install(path):
    """Installiert ohne Konsole. SpdlyClips wird dabei beendet, ersetzt und neu gestartet."""
    folder = cache_dir() / "Update"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "status.txt").unlink(missing_ok=True)
    source = folder / "SpdlyClips"
    shutil.rmtree(source, ignore_errors=True)
    with zipfile.ZipFile(path) as z:
        z.extractall(folder)
    # Bringt das Paket ein neues Python mit, läuft die Installation damit. Das alte wird ja ersetzt.
    python = source / "python" / "python.exe"
    if not python.exists():
        python = Path(sys.executable).with_name("python.exe")
    with open(folder / "installation.log", "wb") as log:
        subprocess.Popen([str(python), "-X", "utf8", str(source / "installieren.py")], cwd=source,
                         creationflags=0x08000000, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)


def status():
    """Letzte Meldung der Installation, wenn sie eine schreibt."""
    try:
        return (cache_dir() / "Update" / "status.txt").read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def clean():
    shutil.rmtree(cache_dir() / "Update", ignore_errors=True)
