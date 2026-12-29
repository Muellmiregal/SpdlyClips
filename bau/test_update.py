# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Prüft den Update-Weg des installierten Programms mit einem lokalen Server statt GitHub."""
import functools
import hashlib
import http.server
import sys
import threading
from pathlib import Path

app, out = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(app))
from spdly import VERSION, updater  # noqa: E402

small, full = out / f"Update-SpdlyClips-{VERSION}.zip", out / f"SpdlyClips-{VERSION}.zip"
updater.VERSION = "2.0.0"
found = updater.find_local(out)
assert found and found.version == VERSION, found
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()


def link(path, digest=""):
    return (f"http://127.0.0.1:{server.server_port}/{path.name}",
            "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest() if digest == "" else digest)


for bad in ("sha256:" + "0" * 64, None):
    try:
        updater.prepare(updater.Update(VERSION, "Test", None, *link(small, bad), link(full)))
    except OSError as e:
        print("abgelehnt:", e)
    else:
        raise SystemExit("Falsche Prüfsumme wurde angenommen")
update = updater.Update(VERSION, "Test", None, *link(small), link(full))
real, updater.current_runtime = updater.current_runtime, lambda: "andere Laufzeit"
assert updater.prepare(update).stat().st_size == full.stat().st_size, "ganzes Paket erwartet"
updater.current_runtime = real
path = updater.prepare(update)
assert path.stat().st_size == small.stat().st_size, "kleines Update erwartet"
updater.install(path)
print("Kleines Update gestartet:", path.stat().st_size, "Bytes")
