"""Windows-Anbindung: Hotkeys (nur aktiv, wenn PoE2 im Vordergrund ist), Kopieren, Zwischenablage."""
import ctypes
import os
import threading
import time
import webbrowser
from ctypes import wintypes as w
from pathlib import Path

from .i18n import t

SCREEN = True           # Taste im Spiel und Lesen vom Bildschirm

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

u32.GetForegroundWindow.restype = w.HWND
u32.GetClipboardData.restype = w.HANDLE
u32.GetClipboardData.argtypes = [w.UINT]
u32.SetClipboardData.restype = w.HANDLE
u32.SetClipboardData.argtypes = [w.UINT, w.HANDLE]
u32.OpenClipboard.argtypes = [w.HWND]
u32.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
u32.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
u32.SetForegroundWindow.argtypes = [w.HWND]
u32.GetAncestor.restype = w.HWND
u32.GetAncestor.argtypes = [w.HWND, w.UINT]
u32.RegisterHotKey.argtypes = [w.HWND, ctypes.c_int, w.UINT, w.UINT]
u32.UnregisterHotKey.argtypes = [w.HWND, ctypes.c_int]
k32.GlobalAlloc.restype = w.HGLOBAL
k32.GlobalAlloc.argtypes = [w.UINT, ctypes.c_size_t]
k32.GlobalLock.restype = ctypes.c_void_p
k32.GlobalLock.argtypes = [w.HGLOBAL]
k32.GlobalUnlock.argtypes = [w.HGLOBAL]

ULONG_PTR = ctypes.c_size_t
GAME_TITLE = "Path of Exile 2"
CF_UNICODETEXT, WM_HOTKEY = 13, 0x0312
VK = {"ctrl": 0x11, "alt": 0x12, "shift": 0x10}
MOD = {"alt": 1, "ctrl": 2, "shift": 4}
MOD_NOREPEAT = 0x4000


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD), ("time", w.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):      # nur für die korrekte Größe der Union
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD), ("dwFlags", w.DWORD), ("time", w.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("u", _U)]


def attach(root):
    """-> Schriftart"""
    try:
        root.iconbitmap(default=str(Path(__file__).with_name("icon.ico")))      # gilt für alle Fenster
    except Exception:
        pass
    return "Segoe UI"


def open_url(url):
    webbrowser.open(url)


def set_dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except OSError:
        pass


def parse_hotkey(s):
    """'Alt+D' -> (Modifikatoren, virtueller Tastencode)"""
    parts = [p.strip().lower() for p in s.split("+") if p.strip()]
    parts = [{"strg": "ctrl", "umschalt": "shift"}.get(p, p) for p in parts]
    if not parts:
        raise ValueError(t("leerer Hotkey"))
    mods = 0
    for p in parts[:-1]:
        if p not in MOD:
            raise ValueError(t("unbekannte Taste: {k}", k=p))
        mods |= MOD[p]
    key = parts[-1]
    if len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key.upper())
    elif key[0] == "f" and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        vk = 0x6F + int(key[1:])
        return mods, vk
    else:
        raise ValueError(t("unbekannte Taste: {k}", k=key))
    if not mods & 3:
        raise ValueError(t("Buchstaben und Ziffern brauchen Strg oder Alt"))
    if mods == 3 and key == "c":
        raise ValueError(t("Ctrl+Alt+C nutzt das Spiel selbst zum Kopieren"))
    return mods, vk


def foreground():
    return u32.GetForegroundWindow()


def is_game(hwnd):
    buf = ctypes.create_unicode_buffer(64)
    u32.GetWindowTextW(hwnd, buf, 64)
    return buf.value == GAME_TITLE or cloud_title(buf.value)


def cloud_title(title):
    """Fenster von GeForce Now: Das Spiel läuft woanders, hier gibt es nur das Bild."""
    return GAME_TITLE in title and "geforce now" in title.lower()


def is_cloud(hwnd):
    buf = ctypes.create_unicode_buffer(64)
    u32.GetWindowTextW(hwnd, buf, 64)
    return cloud_title(buf.value)


def is_own(hwnd):
    pid = w.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value == k32.GetCurrentProcessId()


def window_rect(hwnd):
    r = w.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def cursor():
    p = w.POINT()
    u32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("rcMonitor", w.RECT), ("rcWork", w.RECT), ("dwFlags", w.DWORD)]


u32.MonitorFromPoint.restype = w.HMONITOR
u32.MonitorFromPoint.argtypes = [w.POINT, w.DWORD]
u32.GetMonitorInfoW.argtypes = [w.HMONITOR, ctypes.POINTER(MONITORINFO)]


def key_down(vk):
    return bool(u32.GetAsyncKeyState(vk) & 0x8000)


def _hold_keys(hotkey):
    """Taste zum Offenhalten: die Zusatztaste der Kombination, bei F-Tasten ohne Zusatz die Taste selbst oder Alt."""
    mods, vk = parse_hotkey(hotkey)
    names = [n for n in ("ctrl", "alt") if mods & MOD[n]] or (["shift"] if mods else [])
    return names, vk


def modifier_down(hotkey):
    names, vk = _hold_keys(hotkey)
    return any(key_down(VK[n]) for n in names) if names else key_down(vk) or key_down(VK["alt"])


def hold_name(hotkey):
    names, _ = _hold_keys(hotkey)
    return "+".join({"ctrl": t("Strg"), "alt": "Alt", "shift": t("Umschalt")}[n] for n in names) or hotkey.strip().upper()


def mouse_down():
    return key_down(1)


def on_screen(x, y):
    return bool(u32.MonitorFromPoint(w.POINT(x, y), 0))


def monitor_area(x, y):
    """Ober- und Unterkante des Monitors an diesem Punkt."""
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    u32.GetMonitorInfoW(u32.MonitorFromPoint(w.POINT(x, y), 2), ctypes.byref(mi))
    return mi.rcMonitor.top, mi.rcMonitor.bottom


def monitor_rect(x, y):
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    u32.GetMonitorInfoW(u32.MonitorFromPoint(w.POINT(x, y), 2), ctypes.byref(mi))
    r = mi.rcMonitor
    return r.left, r.top, r.right, r.bottom


def click_without_focus(hwnd):
    """Klicks lassen das Spiel im Vordergrund (WS_EX_NOACTIVATE), sonst fällt es aus dem Vollbild."""
    style = u32.GetWindowLongW(w.HWND(hwnd), -20)
    if not style & 0x08000000:
        u32.SetWindowLongW(w.HWND(hwnd), -20, style | 0x08000000)


def never_activate(hwnd):
    """Fenster nimmt nie den Fokus und lässt Mausklicks durch (WS_EX_NOACTIVATE, WS_EX_TRANSPARENT, WS_EX_LAYERED)."""
    u32.SetWindowLongW(w.HWND(hwnd), -20, u32.GetWindowLongW(w.HWND(hwnd), -20) | 0x08000000 | 0x20 | 0x80000)


def hide_from_capture(hwnd):
    """Fenster ist auf Bildschirmaufnahmen unsichtbar (ab Windows 10 2004). -> ob es geklappt hat"""
    return bool(u32.SetWindowDisplayAffinity(w.HWND(hwnd), 0x11))


def toplevel_hwnd(widget_id):
    return u32.GetAncestor(widget_id, 2)


def focus(hwnd):
    u32.SetForegroundWindow(hwnd)


def _send(keys):
    arr = (INPUT * len(keys))()
    for i, (vk, up) in enumerate(keys):
        arr[i].type = 1
        arr[i].u.ki = KEYBDINPUT(vk, u32.MapVirtualKeyW(vk, 0), 2 if up else 0, 0, 0)
    return u32.SendInput(len(keys), arr, ctypes.sizeof(INPUT)) == len(keys)


def _clipboard(action):
    for _ in range(20):
        if u32.OpenClipboard(None):
            try:
                return action()
            finally:
                u32.CloseClipboard()
        time.sleep(0.01)
    return None


def get_clipboard():
    def read():
        h = u32.GetClipboardData(CF_UNICODETEXT)
        p = h and k32.GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            k32.GlobalUnlock(h)
    return _clipboard(read)


def has_picture():
    """Liegt ein Bild in der Zwischenablage, zum Beispiel von Win+Umschalt+S?"""
    return any(u32.IsClipboardFormatAvailable(f) for f in (2, 8))


def set_clipboard(text):
    data = ctypes.create_unicode_buffer(text)

    def write():
        h = k32.GlobalAlloc(2, ctypes.sizeof(data))
        p = k32.GlobalLock(h)
        ctypes.memmove(p, data, ctypes.sizeof(data))
        k32.GlobalUnlock(h)
        u32.EmptyClipboard()
        u32.SetClipboardData(CF_UNICODETEXT, h)
    _clipboard(write)


def _press_copy(details=True, hold=0.05, settle=0.08):
    """Strg+Alt+C (mit Affix-Details) oder Strg+C. hold: so lange bleibt C unten, falls das Spiel kurze Drücke verpasst.
    Gehaltenes Alt öffnet im Spiel das Inspect-Fenster. Für Strg+C wird es losgelassen und nach settle Sekunden kopiert."""
    held = {n: key_down(vk) for n, vk in VK.items()}
    mods = [n for n in (("ctrl", "alt") if details else ("ctrl",)) if not held[n]]
    lift = held["alt"] and not details
    if lift:
        _send([(VK["alt"], True)])
        time.sleep(settle)
    down = ([(VK["shift"], True)] if held["shift"] else []) + [(VK[n], False) for n in mods] + [(0x43, False)]
    up = [(0x43, True)] + [(VK[n], True) for n in reversed(mods)]
    _send(down)
    time.sleep(hold)                            # mehrere Bilder lang: in einem Rutsch verpasst das Spiel das Loslassen von Alt
    _send(up)
    if "alt" in mods:
        time.sleep(0.03)
        _send([(VK["alt"], True)])              # zur Sicherheit noch einmal, sonst bleibt das Inspect-Fenster stehen
    if lift:
        time.sleep(0.02)
        _send([(VK["alt"], False)])


def copy_item(timeout=1.4, on_slow=None, stop=None, log=lambda s: None):
    """Lässt das Spiel das Item unter der Maus kopieren und gibt den Text zurück, sonst None.
    on_slow wird gerufen, wenn das Spiel nicht sofort kopiert, meist liegt dann kein Item unter der Maus.
    stop: Event, das weiteres Warten beendet. Bis dahin wird nachgefasst, denn einzelne Drücke gehen verloren."""
    before = get_clipboard()
    seq = u32.GetClipboardSequenceNumber()
    start = time.time()
    _press_copy()
    held = "+".join(n for n, vk in VK.items() if key_down(vk)) or "keine"
    used, again = "Strg+Alt+C", [(0.13, False), (0.45, True), (0.7, False)]                # True: mit Affix-Details
    while (gone := time.time() - start) < timeout and not (stop and stop.is_set()):
        if on_slow and gone > 0.36:                        # erst nach dem ersten Strg+C, denn dafür verschwinden die eigenen Fenster
            on_slow()
            on_slow = None
        if again and gone > again[0][0]:
            details = again.pop(0)[1]
            _press_copy(details, 0.05, 0.08 if again else 0.18)      # beim letzten Versuch mit mehr Geduld
            used = "Strg+Alt+C, zweiter Versuch" if details else "Strg+C"
        if u32.GetClipboardSequenceNumber() != seq:
            time.sleep(0.02)
            text = get_clipboard()
            if text and "\n--------" in text.replace("\r", ""):      # Sprache prüft erst der Parser
                if before is not None:
                    set_clipboard(before)
                if gone > 0.3 or used != "Strg+Alt+C":
                    log(f"Kopieren: Item erst nach {gone:.1f}s mit {used}, gehalten: {held}")
                return text
        time.sleep(0.015)
    if stop and stop.is_set():
        log(f"Kopieren: kein Item, aber bekannte Namen im Bild nach {gone:.1f}s, gehalten: {held}")
    else:
        log("Kopieren: kein Item, Zwischenablage " + ("unverändert" if u32.GetClipboardSequenceNumber() == seq else "geändert, aber ohne Item-Text") + f", gehalten: {held}")
    return None


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", w.USHORT), ("usUsage", w.USHORT), ("dwFlags", w.DWORD), ("hwndTarget", w.HWND)]


class RAWMOUSE(ctypes.Structure):           # RAWINPUTHEADER (24 Byte) + RAWMOUSE
    _fields_ = [("header", ctypes.c_byte * (8 + 2 * ctypes.sizeof(ctypes.c_void_p))), ("usFlags", w.USHORT), ("pad", w.USHORT),
                ("usButtonFlags", w.USHORT), ("usButtonData", w.USHORT), ("rest", ctypes.c_byte * 16)]


u32.CreateWindowExW.restype = w.HWND
u32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
u32.DestroyWindow.argtypes = [w.HWND]
u32.GetRawInputData.argtypes = [w.LPARAM, w.UINT, w.LPVOID, ctypes.POINTER(w.UINT), w.UINT]


class Wheel:
    """Meldet das Mausrad, während das Spiel vorn ist. Nur lesend und nur zwischen open() und close()."""

    def __init__(self):
        self.hwnd = None

    def open(self):
        self.hwnd = u32.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, w.HWND(-3), None, None, None)     # HWND_MESSAGE
        dev = RAWINPUTDEVICE(1, 2, 0x100, self.hwnd)                                                        # Maus, RIDEV_INPUTSINK
        u32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(dev))

    def close(self):
        if self.hwnd:
            dev = RAWINPUTDEVICE(1, 2, 1, None)                                                             # RIDEV_REMOVE
            u32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(dev))
            u32.DestroyWindow(self.hwnd)
            self.hwnd = None

    def turned(self):
        """Seit dem letzten Aufruf am Rad gedreht?"""
        msg, hit = w.MSG(), False
        while self.hwnd and u32.PeekMessageW(ctypes.byref(msg), self.hwnd, 0xFF, 0xFF, 1):
            raw, size = RAWMOUSE(), w.UINT(ctypes.sizeof(RAWMOUSE))
            if u32.GetRawInputData(msg.lParam, 0x10000003, ctypes.byref(raw), ctypes.byref(size), ctypes.sizeof(raw.header)) not in (0, 0xFFFFFFFF):
                hit = hit or bool(raw.usButtonFlags & 0x400)
            u32.DefWindowProcW(w.HWND(self.hwnd), 0xFF, w.WPARAM(msg.wParam), w.LPARAM(msg.lParam))
        return hit


class HotkeyThread(threading.Thread):
    """Registriert die Tasten nur, solange PoE2 vorn ist. In anderen Programmen bleiben sie frei."""

    def __init__(self, hotkeys, on_close, overlay_visible, on_error):
        super().__init__(daemon=True)
        self.hotkeys, self.on_close = hotkeys, on_close      # hotkeys: [(Taste, Aktion), ...]
        self.overlay_visible, self.on_error = overlay_visible, on_error
        self.changed = False
        self.running = True
        self.pressed = 0        # Taste der letzten Auslösung, bis sie losgelassen wird

    def set_hotkeys(self, hotkeys):
        self.hotkeys, self.changed = hotkeys, True

    def _fire(self, action, vk):
        """Ein Tastendruck löst genau einmal aus. Das Kopieren hebt sonst MOD_NOREPEAT auf, und Halten prüft endlos neu."""
        if self.pressed == vk and key_down(vk):
            return
        self.pressed = vk
        action(foreground())
        msg = w.MSG()                           # Wiederholungen, die währenddessen aufgelaufen sind
        while u32.PeekMessageW(ctypes.byref(msg), None, WM_HOTKEY, WM_HOTKEY, 1):
            if msg.wParam == 2:
                self.on_close()

    def run(self):
        msg = w.MSG()
        active, failed, esc_on = {}, set(), False
        while self.running:
            game = is_game(foreground())
            if self.changed or (active and not game):
                for i in active:
                    u32.UnregisterHotKey(None, i)
                active = {}
                if self.changed:
                    failed, self.changed = set(), False
            if game and not active:
                for i, (key, action) in enumerate(self.hotkeys, 10):
                    mods, vk = parse_hotkey(key)
                    if u32.RegisterHotKey(None, i, mods | MOD_NOREPEAT, vk):
                        active[i] = action, vk
                    elif key not in failed:
                        failed.add(key)
                        self.on_error(t("{key} ist schon von einem anderen Programm belegt. Bitte andere Taste wählen.", key=key))
            want_esc = game and self.overlay_visible()
            if want_esc and not esc_on:
                esc_on = bool(u32.RegisterHotKey(None, 2, MOD_NOREPEAT, 0x1B))
            elif not want_esc and esc_on:
                u32.UnregisterHotKey(None, 2)
                esc_on = False
            for _ in range(8):
                if self.pressed and not key_down(self.pressed):
                    self.pressed = 0
                while u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                    if msg.message == WM_HOTKEY:
                        if msg.wParam in active:
                            self._fire(*active[msg.wParam])
                        elif msg.wParam == 2:
                            self.on_close()
                time.sleep(0.012)
        for i in (2, *active):
            u32.UnregisterHotKey(None, i)


def single_instance(wait=0):
    """Nach einem Update bis zu wait Sekunden warten, bis die alte Version zu ist.
    Auch die alten Namen (bis 0.9.5) belegen, sonst reagieren mehrere Versionen auf dieselbe Taste."""
    global _mutexes
    end = time.monotonic() + wait
    while True:
        _mutexes, free = [], True
        for name in ("PoE2PriceChecker", "PoE2PriceCheck", "PoE2Preischeck"):
            ctypes.set_last_error(0)
            _mutexes.append(k32.CreateMutexW(None, False, name + os.environ.get("PRICECHECK_INSTANCE", "")))
            free = free and ctypes.get_last_error() != 183
        if free or time.monotonic() >= end:
            return free
        for m in _mutexes:              # sonst hielte das Warten selbst die Namen belegt
            k32.CloseHandle(m)
        time.sleep(.3)


def message(text):
    u32.MessageBoxW(None, text, "LootScale", 0x40)
