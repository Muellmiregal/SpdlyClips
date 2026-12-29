# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Spielerkennung über Pfad, Prozessname und Fenstertitel."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

from . import win

OTHER = "Sonstiges"
GAME_PATHS = ("\\steamapps\\common\\", "\\epic games\\", "\\riot games\\", "\\xboxgames\\", "\\gog galaxy\\games\\",
              "\\gog games\\", "\\ubisoft game launcher\\games\\", "\\ea games\\", "\\origin games\\",
              "\\battle.net games\\", "\\rockstar games\\", "\\roblox\\versions\\", "\\fivem\\",
              "\\call of duty\\", "\\overwatch\\", "\\world of warcraft\\", "\\diablo ", "\\hearthstone\\")
NOT_GAMES = set("""explorer chrome firefox msedge opera opera_gx brave vivaldi discord discordptb discordcanary spotify vlc
steam steamwebhelper epicgameslauncher epicwebhelper riotclientux riotclientservices riotclientuxrender battle.net eadesktop
origin upc ubisoftconnect galaxyclient galaxyclienthelper launcher minecraftlauncher curseforge rockstarservice
socialclubhelper obs64 obs32 teams ms-teams slack telegram whatsapp signal zoom skype code devenv notepad notepad++ winword
excel powerpnt outlook onenote acrobat acrord32 photoshop premiere afterfx blender gimp-2.10 cmd powershell pwsh
windowsterminal wt taskmgr mmc regedit systemsettings searchhost startmenuexperiencehost lockapp screenclippinghost
snippingtool mspaint photos microsoft.photos video.ui wmplayer mpc-hc64 mpv potplayermini64 netflix parsec anydesk
teamviewer mstsc virtualbox virtualboxvm vmware rtss msiafterburner wallpaper32 wallpaper64 nvidia app nvcplui claude
python pythonw spdly""".split())
JAVA = {"javaw", "java"}


def safe_name(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name)
    name = re.sub(r"[™®©]", "", name)
    name = re.sub(r"\s+", " ", name).strip(" .")[:80].strip(" .")
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name):
        name = "_" + name
    return name


def java_title(title):
    """„Minecraft* 1.21.4 - Mehrspieler (Server)“ -> „Minecraft“"""
    if title.lower().startswith("minecraft"):
        return "Minecraft"
    title = re.split(r"\s[-–—|]\s", title)[0].replace("*", "")
    return re.split(r"\s*[\[(]?\bv?\d+\.\d+", title)[0].strip()


@lru_cache(maxsize=256)
def steam_name(exe):
    m = re.match(r"(?i)(.*\\steamapps)\\common\\([^\\]+)\\", exe)
    if not m:
        return ""
    folder = m.group(2)
    try:
        for acf in Path(m.group(1)).glob("appmanifest_*.acf"):
            text = acf.read_text("utf-8", "ignore")
            inst = re.search(r'"installdir"\s+"([^"]+)"', text)
            if inst and inst.group(1).lower() == folder.lower():
                name = re.search(r'"name"\s+"([^"]+)"', text)
                return name.group(1) if name else folder
    except OSError:
        pass
    return folder


@lru_cache(maxsize=256)
def epic_name(exe):
    base = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Epic/EpicGamesLauncher/Data/Manifests"
    try:
        for item in base.glob("*.item"):
            try:
                data = json.loads(item.read_text("utf-8", "ignore"))
            except ValueError:
                continue
            loc = str(data.get("InstallLocation", "")).replace("/", "\\").rstrip("\\").lower()
            if loc and exe.lower().startswith(loc + "\\"):
                return str(data.get("DisplayName", ""))
    except OSError:
        pass
    return ""


@lru_cache(maxsize=256)
def cached_product(exe):
    try:
        return win.product_name(exe)
    except OSError:
        return ""


def classify(exe, title, fullscreen, game_map, product=cached_product):
    """Spielname oder None, wenn es kein Spiel ist."""
    fname = exe.replace("/", "\\").rsplit("\\", 1)[-1].lower()
    stem = fname[:-4] if fname.endswith(".exe") else fname
    for key, folder in game_map.items():
        if key.lower() in (fname, stem):
            return safe_name(folder) or None
    if not fname:                                  # geschützter Prozess, z. B. durch Anti-Cheat
        return safe_name(title) or None if fullscreen else None
    if stem in NOT_GAMES or "wallpaper_engine" in exe.lower():
        return None
    if stem in JAVA:
        name = java_title(title)
        return safe_name(name) or None if fullscreen or name == "Minecraft" else None
    store = steam_name(exe) or epic_name(exe)
    if store:
        return safe_name(store) or None
    known = any(p in exe.lower() for p in GAME_PATHS) or stem == "minecraft.windows"
    if not known and not fullscreen:
        return None
    if stem == "applicationframehost":
        return safe_name(title) or None
    name = product(exe)
    if not name or re.search(r"(?i)unreal engine|^bootstrap|microsoft® windows|^unity$", name):
        name = re.sub(r"(?i)[-_ ]?(win64|win32|x64|x86|shipping|dx11|dx12|vulkan)", "", exe.rsplit("\\", 1)[-1][:-4])
    return safe_name(name) or None


def game_of(hwnd, game_map):
    if not win.window_alive(hwnd):
        return None
    return classify(win.window_exe(hwnd), win.window_title(hwnd), win.is_fullscreen(hwnd), game_map)
