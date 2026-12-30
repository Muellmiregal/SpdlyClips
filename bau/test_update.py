# SpdlyClips - Autor: SpeedDenis - KI-generiert
"""Prüft den Update-Weg des installierten Programms mit einem lokalen Server statt GitHub."""
import functools
import hashlib
import http.server
import shutil
import subprocess
import sys
import tempfile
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
# Abgelaufenes Stammzertifikat in Windows: Die mitgelieferte Liste muss einspringen, aber nie ungeprüft
import ssl  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

normal, calls = urllib.request.urlopen, []


def broken(req, timeout=None, context=None):
    calls.append(context)
    if context is None:
        raise urllib.error.URLError(ssl.SSLCertVerificationError("certificate has expired"))
    return normal(req, timeout=timeout, context=context)


urllib.request.urlopen = broken
# Nur die Verbindung zählt: Während eine Veröffentlichung gebaut wird, hängen noch keine Dateien daran
updater.find_online("Muellmiregal/SpdlyClips")
assert len(calls) == 2 and calls[1].verify_mode == ssl.CERT_REQUIRED and calls[1].check_hostname, calls
print("Mozilla-Liste erreicht GitHub")
# Gegenprobe: ein Server mit falschem Zertifikat wird auch mit der eigenen Liste abgelehnt
temp = Path(tempfile.mkdtemp())
openssl = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=localhost", "-addext",
                "subjectAltName=DNS:localhost", "-keyout", str(temp / "k.pem"), "-out", str(temp / "c.pem")], check=True,
               capture_output=True)
fake = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(temp / "c.pem", temp / "k.pem")
fake.socket = tls.wrap_socket(fake.socket, server_side=True)
threading.Thread(target=fake.serve_forever, daemon=True).start()
try:
    updater.open_url(urllib.request.Request(f"https://localhost:{fake.server_port}/"), 15)
except urllib.error.URLError as e:
    assert isinstance(e.reason, ssl.SSLCertVerificationError), e
    print("Falsches Zertifikat abgelehnt:", updater.explain(e))
else:
    raise SystemExit("Falsches Zertifikat wurde angenommen")
urllib.request.urlopen = normal
update = updater.Update(VERSION, "Test", None, *link(small), link(full))
real, updater.current_runtime = updater.current_runtime, lambda: "andere Laufzeit"
assert updater.prepare(update).stat().st_size == full.stat().st_size, "ganzes Paket erwartet"
updater.current_runtime = real
path = updater.prepare(update)
assert path.stat().st_size == small.stat().st_size, "kleines Update erwartet"
updater.install(path)
print("Kleines Update gestartet:", path.stat().st_size, "Bytes")
