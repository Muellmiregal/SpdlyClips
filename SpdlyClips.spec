# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
import importlib.util
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata

datas = [("spdly/assets", "spdly/assets"), ("licenses", "licenses")] + collect_data_files("imageio_ffmpeg", include_py_files=False)
binaries, hidden = [], ["comtypes.stream", "_webrtcvad"]
for pkg in ("windows_capture", "pyaudiowpatch", "soxr"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h

for pkg, pattern in (("pyrnnoise", "rnnoise.dll"), ("proctap", "_native*.pyd")):
    folder = importlib.util.find_spec(pkg).submodule_search_locations[0]
    datas += [(str(f), "spdly/native") for f in Path(folder).glob(pattern)]

# Lizenztexte der Pakete beilegen
for pkg in ("PySide6-Essentials", "shiboken6", "soxr", "opencv-python", "PyAudioWPatch", "pyrnnoise", "numpy", "psutil",
            "windows-capture", "proc-tap", "webrtcvad-wheels", "mss", "comtypes", "pycaw", "imageio-ffmpeg"):
    try:
        datas += copy_metadata(pkg)
    except Exception:
        pass

a = Analysis(["main.py"], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "PIL", "scipy", "pyrnnoise", "proctap"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SpdlyClips", console=False,
          icon="spdly/assets/spdly.ico", version="version_info.txt", upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="SpdlyClips", upx=False)
