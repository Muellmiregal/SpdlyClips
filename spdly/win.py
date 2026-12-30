# SpdlyClips - Clip-Programm für Windows
# Autor: SpeedDenis
# KI-generiert: Dieses Programm wurde mit KI generiert.
"""Windows-Funktionen: Fenster, Bildschirme, Hotkey. Liest nur, verändert nichts in Spielen."""
import ctypes
import os
import sys
import threading
from collections import namedtuple

IS_WIN = sys.platform == "win32"
Monitor = namedtuple("Monitor", "index device name x y w h primary")
MOD_ALT, MOD_CTRL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 1, 2, 4, 8, 0x4000
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "XamlExplorerHostIslandWindow",
                 "MultitaskingViewFrame", "TaskSwitcherWnd", "ForegroundStaging", "NotifyIconOverflowWindow",
                 "TopLevelWindowForOverflowXamlIsland", "Windows.UI.Core.CoreWindow"}

if IS_WIN:
    from ctypes import wintypes as wt
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    dwmapi = ctypes.WinDLL("dwmapi")
    version = ctypes.WinDLL("version")

    class MONITORINFOEX(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                    ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]

    class DISPLAY_DEVICE(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("DeviceName", wt.WCHAR * 32), ("DeviceString", wt.WCHAR * 128),
                    ("StateFlags", wt.DWORD), ("DeviceID", wt.WCHAR * 128), ("DeviceKey", wt.WCHAR * 128)]

    MONITORENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)

    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def _sig(fn, res, *args):
        fn.restype, fn.argtypes = res, args

    _sig(user32.EnumWindows, wt.BOOL, WNDENUMPROC, wt.LPARAM)
    _sig(user32.GetForegroundWindow, wt.HWND)
    _sig(user32.GetAncestor, wt.HWND, wt.HWND, wt.UINT)
    _sig(user32.IsWindow, wt.BOOL, wt.HWND)
    _sig(user32.IsWindowVisible, wt.BOOL, wt.HWND)
    _sig(user32.IsIconic, wt.BOOL, wt.HWND)
    _sig(user32.GetWindowRect, wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT))
    _sig(user32.GetClientRect, wt.BOOL, wt.HWND, ctypes.POINTER(wt.RECT))
    _sig(user32.GetClassNameW, ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
    _sig(user32.GetWindowTextLengthW, ctypes.c_int, wt.HWND)
    _sig(user32.GetWindowTextW, ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
    _sig(user32.GetWindowThreadProcessId, wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD))
    _sig(user32.EnumDisplayMonitors, wt.BOOL, wt.HDC, ctypes.POINTER(wt.RECT), MONITORENUMPROC, wt.LPARAM)
    _sig(user32.GetMonitorInfoW, wt.BOOL, wt.HMONITOR, ctypes.c_void_p)
    _sig(user32.EnumDisplayDevicesW, wt.BOOL, wt.LPCWSTR, wt.DWORD, ctypes.c_void_p, wt.DWORD)
    _sig(user32.RegisterHotKey, wt.BOOL, wt.HWND, ctypes.c_int, wt.UINT, wt.UINT)
    _sig(user32.UnregisterHotKey, wt.BOOL, wt.HWND, ctypes.c_int)
    _sig(user32.GetMessageW, ctypes.c_int, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT)
    _sig(user32.PeekMessageW, wt.BOOL, ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT)
    _sig(user32.PostThreadMessageW, wt.BOOL, wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM)
    _sig(kernel32.GetCurrentThreadId, wt.DWORD)
    _sig(kernel32.OpenProcess, wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
    _sig(kernel32.CloseHandle, wt.BOOL, wt.HANDLE)
    _sig(kernel32.QueryFullProcessImageNameW, wt.BOOL, wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD))
    _sig(dwmapi.DwmGetWindowAttribute, ctypes.c_long, wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD)
    _sig(version.GetFileVersionInfoSizeW, wt.DWORD, wt.LPCWSTR, ctypes.POINTER(wt.DWORD))
    _sig(version.GetFileVersionInfoW, wt.BOOL, wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p)
    _sig(version.VerQueryValueW, wt.BOOL, ctypes.c_void_p, wt.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
         ctypes.POINTER(wt.UINT))


def list_monitors():
    """Alle Bildschirme in der Reihenfolge, die auch die Aufnahme-Schnittstelle benutzt."""
    if not IS_WIN:
        return [Monitor(1, "TEST1", "Testbildschirm", 0, 0, 1920, 1080, True)]
    found = []

    def cb(hmon, _dc, _rect, _lp):
        mi = MONITORINFOEX()
        mi.cbSize = ctypes.sizeof(mi)
        index = len(found) + 1
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            dd = DISPLAY_DEVICE()
            dd.cb = ctypes.sizeof(dd)
            name = ""
            if user32.EnumDisplayDevicesW(mi.szDevice, 0, ctypes.byref(dd), 0):
                name = dd.DeviceString
            r = mi.rcMonitor
            found.append(Monitor(index, mi.szDevice, name or "Bildschirm", r.left, r.top,
                                 r.right - r.left, r.bottom - r.top, bool(mi.dwFlags & 1)))
        else:
            found.append(None)
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
    return [m for m in found if m]


def shows_border():
    """Windows 10 malt um jede Aufnahme einen gelben Rand, den Programme nicht abschalten können."""
    return IS_WIN and sys.getwindowsversion().build < 20348


def primary_monitor():
    mons = list_monitors()
    return next((m for m in mons if m.primary), mons[0] if mons else None)


def window_alive(hwnd):
    return bool(IS_WIN and hwnd and user32.IsWindow(hwnd))


def window_minimized(hwnd):
    return bool(IS_WIN and user32.IsIconic(hwnd))


def window_title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def titles_of(pid):
    """Titel aller sichtbaren Fenster eines Prozesses."""
    found = []

    def cb(hwnd, _lp):
        if window_pid(hwnd) == pid and user32.IsWindowVisible(hwnd):
            title = window_title(hwnd).strip()
            if title:
                found.append(title)
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return found


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command():
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    return f'"{pyw if os.path.exists(pyw) else sys.executable}" "{main}" --minimiert'


def get_autostart():
    """Aktueller Autostart-Befehl oder leer."""
    if not IS_WIN:
        return ""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, "SpdlyClips")[0]
    except OSError:
        return ""


def set_autostart(enabled):
    """Trägt SpdlyClips beim Windows-Start des angemeldeten Benutzers ein oder aus. Schreibt nur bei Änderungen."""
    if not IS_WIN or get_autostart() == (autostart_command() if enabled else ""):
        return
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, "SpdlyClips", 0, winreg.REG_SZ, autostart_command())
        else:
            winreg.DeleteValue(key, "SpdlyClips")


UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
SETUP_ENTRY = UNINSTALL + r"\{8C5B2C56-6C0B-4D0B-9C1E-5B1D5A7C2E11}_is1"


def remove_setup_entry():
    """Entfernt den Eintrag eines früheren Setups, dessen Dateien ersetzt wurden."""
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, SETUP_ENTRY)
    except FileNotFoundError:
        pass


def set_setup_version(version_text):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SETUP_ENTRY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, version_text)
    except FileNotFoundError:
        pass


def has_app_entry():
    import winreg
    for path in (UNINSTALL + r"\SpdlyClips", SETUP_ENTRY):
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, path))
            return True
        except FileNotFoundError:
            continue
    return False


def window_rect(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def window_pid(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def window_exe(hwnd):
    """Pfad der .exe, mit den geringstmöglichen Rechten abgefragt."""
    handle = kernel32.OpenProcess(0x1000, False, window_pid(hwnd))
    if not handle:
        return ""
    try:
        size = wt.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        ok = kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
        return buf.value if ok else ""
    finally:
        kernel32.CloseHandle(handle)


def foreground_window():
    """Aktives Fenster oder None bei Desktop, Taskleiste und SpdlyClips selbst."""
    if not IS_WIN:
        return None
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    hwnd = user32.GetAncestor(hwnd, 2) or hwnd
    if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or window_pid(hwnd) == os.getpid():
        return None
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    if buf.value in SHELL_CLASSES:
        return None
    cloaked = wt.DWORD()
    if dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4) == 0 and cloaked.value:
        return None
    _, _, w, h = window_rect(hwnd)
    return hwnd if w >= 160 and h >= 120 else None


def is_fullscreen(hwnd):
    r = window_rect(hwnd)
    return any(r[0] <= m.x and r[1] <= m.y and r[0] + r[2] >= m.x + m.w and r[1] + r[3] >= m.y + m.h
               for m in list_monitors())


def product_name(path, entry="ProductName"):
    """Produktname (oder ein anderer Eintrag) aus den Dateieigenschaften einer .exe."""
    size = version.GetFileVersionInfoSizeW(path, None)
    if not size:
        return ""
    data = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(path, 0, size, data):
        return ""
    ptr, n = ctypes.c_void_p(), wt.UINT()
    langs = []
    if version.VerQueryValueW(data, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value >= 4:
        words = ctypes.cast(ptr, ctypes.POINTER(wt.WORD))
        langs = [f"{words[i]:04x}{words[i + 1]:04x}" for i in range(0, n.value // 2 - 1, 2)]
    for lang in langs + ["040904b0", "040904e4", "000004b0"]:
        if version.VerQueryValueW(data, f"\\StringFileInfo\\{lang}\\{entry}", ctypes.byref(ptr),
                                  ctypes.byref(n)) and n.value and ptr.value:
            text = ctypes.wstring_at(ptr.value).strip()
            if text:
                return text
    return ""


class Hotkey:
    """Globaler Hotkey über RegisterHotKey in einem eigenen Thread."""

    def __init__(self, callback):
        self.callback = callback
        self._thread = None
        self._tid = 0

    def register(self, vk, mods):
        """True bei Erfolg, False wenn ein anderes Programm die Taste belegt."""
        self.unregister()
        if not IS_WIN:
            return True
        ready = threading.Event()
        result = []

        def loop():
            msg = wt.MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)   # Nachrichtenschlange anlegen
            self._tid = kernel32.GetCurrentThreadId()
            ok = bool(user32.RegisterHotKey(None, 1, mods | MOD_NOREPEAT, vk))
            result.append(ok)
            ready.set()
            if not ok:
                return
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:
                    self.callback()
            user32.UnregisterHotKey(None, 1)

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()
        ready.wait(2)
        return bool(result and result[0])

    def unregister(self):
        if self._thread and self._thread.is_alive():
            user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)
            self._thread.join(2)
        self._thread = None


def shell_run(path, arguments):
    """Startet eine Datei wie per Doppelklick, damit Windows seine eigenen Prüfungen durchführt."""
    fn = ctypes.windll.shell32.ShellExecuteW
    fn.restype = ctypes.c_void_p
    fn.argtypes = [ctypes.c_void_p] + [ctypes.c_wchar_p] * 4 + [ctypes.c_int]
    code = fn(None, "open", str(path), arguments, None, 1) or 0
    if code <= 32:
        raise OSError("Windows hat den Start verhindert oder du hast ihn abgebrochen.")


def _folder(csidl):
    from pathlib import Path
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
    return Path(buf.value)


def shortcut_paths():
    """Startmenü und Desktop."""
    return [_folder(0x02) / "SpdlyClips.lnk", _folder(0x10) / "SpdlyClips.lnk"] if IS_WIN else []


def create_shortcut(link, target, arguments, folder, icon):
    import comtypes
    from comtypes.client import CreateObject
    from comtypes.persist import IPersistFile
    from comtypes.shelllink import IShellLinkW, ShellLink
    comtypes.CoInitialize()
    obj = CreateObject(ShellLink, interface=IShellLinkW)
    obj.SetPath(str(target))
    obj.SetArguments(arguments)
    obj.SetWorkingDirectory(str(folder))
    obj.SetIconLocation(str(icon), 0)
    obj.SetDescription("Clips aufnehmen, ansehen und schneiden")
    link.parent.mkdir(parents=True, exist_ok=True)
    obj.QueryInterface(IPersistFile).Save(str(link), True)


def set_app_entry(values):
    """Eintrag unter Windows-Einstellungen > Apps > Installierte Apps. None entfernt ihn."""
    if not IS_WIN:
        return
    import winreg
    path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\SpdlyClips"
    if values is None:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except FileNotFoundError:
            pass
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name, value in values.items():
            kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
            winreg.SetValueEx(key, name, 0, kind, value)
