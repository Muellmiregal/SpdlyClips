# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Prüft den Update-Weg des Programms mit dem echten Setup und einem lokalen Server statt GitHub."""
import functools
import hashlib
import http.server
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spdly import VERSION, updater  # noqa: E402

setup = Path(sys.argv[1]).resolve()
updater.VERSION = "2.0.0"
updater.FROZEN = setup.suffix == ".exe"
updater.ASSET = r"SpdlyClips-Setup.*\.exe" if updater.FROZEN else r"SpdlyClips.*\.zip"
found = updater.find_local(setup.parent)
assert found and found.version == VERSION and found.path == setup, found
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(setup.parent))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/{setup.name}"
digest = "sha256:" + hashlib.sha256(setup.read_bytes()).hexdigest()
for bad in ("sha256:" + "0" * 64, None):
    try:
        updater.prepare(updater.Update(VERSION, "Test", None, url, bad))
    except OSError as e:
        print("abgelehnt:", e)
    else:
        raise SystemExit("Falsche Prüfsumme wurde angenommen")
steps = []
path = updater.prepare(updater.Update(VERSION, "Test", None, url, digest), steps.append)
assert steps[-1] == 1.0 and path.stat().st_size == setup.stat().st_size
updater.install(path, False)
print("Setup gestartet:", path)
