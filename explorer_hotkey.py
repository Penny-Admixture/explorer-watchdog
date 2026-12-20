"""Manual Ctrl+Shift+7 hotkey to relaunch the Windows shell.

Independent of Explorer: this process registers a real global hotkey with
RegisterHotKey and runs its own message loop, so it still works when the
taskbar is gone. Manual only. It never kills Explorer and never polls.

Behavior on Ctrl+Shift+7:
  * Shell_TrayWnd or Progman exists: log a no-op, open nothing.
  * Both absent: launch C:\\Windows\\explorer.exe exactly once, with a
    five second debounce against repeated presses.
Either way a brief fading overlay, owned by a child of this independent
process (never by Explorer), says what happened in large pink cursive
with a teal shadow. The overlay is topmost, transparent, click-through,
never activated, and has no taskbar button, so it steals no focus.
Process-name existence is not used as shell proof, because folder-window
explorer.exe processes can survive a dead shell.

Ctrl+Shift+8 types the special= entry from
C:\\Users\\llm_development\\passwords.txt at the cursor, read fresh on
every press. Typing is SendInput unicode, never the clipboard, so
clipboard history and contents are untouched. The value is never
logged, printed, or shown in the overlay.
"""

import ctypes
import logging
import os
import subprocess
import sys
import time
import traceback
from ctypes import wintypes

VERSION = 4
APP_NAME = "ExplorerHotkey"
AUMID = "PennyAdmixture.ExplorerWatchdog.Hotkey"
EXPLORER_EXE = r"C:\Windows\explorer.exe"
POWERSHELL_EXE = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
DEBOUNCE_S = 5.0
HOTKEY_ID = 1
PASSWORD_HOTKEY_ID = 2
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
VK_7 = 0x37
VK_8 = 0x38
VK_CONTROL = 0x11
VK_SHIFT = 0x10
WM_HOTKEY = 0x0312
PASSWORDS_PATH = r"C:\Users\llm_development\passwords.txt"
PASSWORD_DEBOUNCE_S = 0.5
MODIFIER_RELEASE_TIMEOUT_S = 3.0

MESSAGES = {
    "noop": "Ctrl+Shift+7 - Explorer already running",
    "launched": "Ctrl+Shift+7 - Explorer restart",
    "debounced": "Ctrl+Shift+7 - Explorer restart already requested",
    "inserted": "Ctrl+Shift+8 - special inserted",
    "missing_file": "Ctrl+Shift+8 - passwords.txt missing",
    "no_special": "Ctrl+Shift+8 - no special entry",
    "password_debounced": "Ctrl+Shift+8 - already inserted",
}
# Girly cursive first, all verified installed on Penny's PC 2026-12-14
# (registry entry plus exact GDI face match, no missing glyphs).
FONT_PREFERENCES = [
    "Better Together Script",
    "Brownie Girly",
    "Cute Love Story",
    "Lovely Day",
    "Heather Script Two",
    "Segoe Script",
    "Brush Script MT",
    "Lucida Handwriting",
    "Monotype Corsiva",
]
FONT_MAX_PX = 150
FONT_MIN_PX = 36
PINK = (255, 95, 180)
TEAL = (0, 220, 210)
HOLD_MS = 1100
FADE_MS = 700

user32 = ctypes.windll.user32 if sys.platform == "win32" else None
gdi32 = ctypes.windll.gdi32 if sys.platform == "win32" else None
HERE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(HERE, "explorer-hotkey.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8")],
)
log = logging.getLogger(APP_NAME)


def shell_present(find_window=None):
    """True if the taskbar or desktop shell window exists."""
    if find_window is None:
        find_window = lambda name: user32.FindWindowW(name, None)
    tray = find_window("Shell_TrayWnd")
    progman = find_window("Progman")
    log.info("shell check: Shell_TrayWnd=%s Progman=%s", tray, progman)
    return bool(tray or progman)


def launch_shell():
    log.warning("shell absent: launching %s", EXPLORER_EXE)
    return subprocess.Popen([EXPLORER_EXE], cwd=r"C:\Windows")


def alpha_at(elapsed_ms):
    """Overlay opacity: full during the hold, linear fade, then gone."""
    if elapsed_ms <= HOLD_MS:
        return 255
    if elapsed_ms >= HOLD_MS + FADE_MS:
        return 0
    return int(round(255 * (1.0 - (elapsed_ms - HOLD_MS) / FADE_MS)))


def choose_font(installed):
    """First preferred cursive actually installed; Segoe Script last."""
    have = {name.lower() for name in installed}
    for name in FONT_PREFERENCES:
        if name.lower() in have:
            return name
    return "Segoe Script"


def installed_fonts():
    """Font family names from the Windows font registry, both hives."""
    import winreg
    names = []
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            key = winreg.OpenKey(
                hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
        except OSError:
            continue
        i = 0
        while True:
            try:
                value_name, _data, _typ = winreg.EnumValue(key, i)
            except OSError:
                break
            i += 1
            for suffix in (" (TrueType)", " (OpenType)", " (All res)"):
                if value_name.endswith(suffix):
                    value_name = value_name[:-len(suffix)]
            names.append(value_name.strip())
        winreg.CloseKey(key)
    return names


def show_overlay_async(message):
    """Spawn the overlay as a child so hotkey handling never blocks."""
    if sys.platform != "win32":
        return None
    try:
        return subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), "--overlay", message],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        log.error("overlay spawn failed:\n%s", traceback.format_exc())
        return None


def handle_hotkey(state, now=None, present=None, launcher=None, overlay=None):
    """One hotkey press. Returns launched, noop, or debounced."""
    now = time.monotonic() if now is None else now
    present = shell_present() if present is None else present
    launcher = launch_shell if launcher is None else launcher
    overlay = show_overlay_async if overlay is None else overlay
    if present:
        log.info("Ctrl+Shift+7: shell present, no-op, nothing opened")
        result = "noop"
    elif now - state.get("last_launch", -1e9) < DEBOUNCE_S:
        log.info("Ctrl+Shift+7: shell absent but debounced")
        result = "debounced"
    else:
        state["last_launch"] = now
        launcher()
        log.info("Ctrl+Shift+7: shell launch issued")
        result = "launched"
    overlay(MESSAGES[result])
    return result


# ---- Ctrl+Shift+8: type special= from passwords.txt ----

def read_special(path=PASSWORDS_PATH):
    """Return (status, value). Status: ok, missing_file, no_special.

    Format matches api-keys.txt: one name=value line per entry, blank
    lines and # comments ignored. The value is returned to the caller
    only; it is never logged here.
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        return "missing_file", None
    except OSError:
        log.error("passwords file unreadable: %s", path)
        return "missing_file", None
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        if name.strip().lower() == "special":
            value = value.strip()
            if value:
                return "ok", value
            return "no_special", None
    return "no_special", None


def utf16_units(text):
    """UTF-16 code units of text, for KEYEVENTF_UNICODE SendInput."""
    raw = text.encode("utf-16-le")
    return [raw[i] | (raw[i + 1] << 8) for i in range(0, len(raw), 2)]


def wait_modifiers_released(timeout=MODIFIER_RELEASE_TIMEOUT_S,
                            key_state=None, sleep=None, clock=None):
    """Wait until Ctrl, Shift, and 8 are physically released.

    Typing while Ctrl/Shift are still held would turn the password
    into shortcuts and shifted characters. Returns True on release,
    False on timeout (caller types anyway; the hotkey press itself
    proves intent and a stuck modifier reading should not eat it).
    """
    if key_state is None:
        key_state = lambda vk: user32.GetAsyncKeyState(vk) & 0x8000
    sleep = time.sleep if sleep is None else sleep
    clock = time.monotonic if clock is None else clock
    deadline = clock() + timeout
    while clock() < deadline:
        if not (key_state(VK_CONTROL) or key_state(VK_SHIFT)
                or key_state(VK_8)):
            return True
        sleep(0.01)
    return False


def type_unicode(text):
    """Type text at the cursor via SendInput. Never the clipboard."""
    wait_modifiers_released()

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                    ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p)]

    class INPUT(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004
    events = []
    for unit in utf16_units(text):
        for flags in (KEYEVENTF_UNICODE,
                      KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
            event = INPUT()
            event.type = INPUT_KEYBOARD
            event.u.ki.wVk = 0
            event.u.ki.wScan = unit
            event.u.ki.dwFlags = flags
            events.append(event)
    array = (INPUT * len(events))(*events)
    sent = user32.SendInput(len(events), array, ctypes.sizeof(INPUT))
    if sent != len(events):
        log.error("SendInput sent %s of %s events, win32 error %d",
                  sent, len(events), ctypes.get_last_error())
        return False
    return True


def handle_password_hotkey(state, now=None, reader=None, typer=None,
                           overlay=None):
    """One Ctrl+Shift+8 press. Returns a MESSAGES key.

    Logs timestamps and outcomes only, never the value or its length.
    """
    now = time.monotonic() if now is None else now
    reader = read_special if reader is None else reader
    typer = type_unicode if typer is None else typer
    overlay = show_overlay_async if overlay is None else overlay
    if now - state.get("last_password", -1e9) < PASSWORD_DEBOUNCE_S:
        log.info("Ctrl+Shift+8: debounced")
        result = "password_debounced"
        overlay(MESSAGES[result])
        return result
    status, value = reader()
    if status != "ok":
        log.info("Ctrl+Shift+8: %s", status)
        overlay(MESSAGES[status])
        return status
    state["last_password"] = now
    typer(value)
    log.info("Ctrl+Shift+8: special inserted")
    overlay(MESSAGES["inserted"])
    return "inserted"


# ---- fading overlay (child process, pure Win32, no Explorer) ----

WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
LWA_COLORKEY = 0x00000001
LWA_ALPHA = 0x00000002
SW_SHOWNOACTIVATE = 4
WM_PAINT = 0x000F
WM_TIMER = 0x0113
WM_DESTROY = 0x0002
TRANSPARENT_BK = 1
ANTIALIASED_QUALITY = 4
FW_BOLD = 700


def _colorref(rgb):
    r, g, b = rgb
    return r | (g << 8) | (b << 16)


def run_overlay(message):
    """Large pink cursive, teal shadow, transparent, click-through."""
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass
    for fn, rest in (("CreateWindowExW", wintypes.HWND),
                     ("GetForegroundWindow", wintypes.HWND),
                     ("MonitorFromWindow", ctypes.c_void_p),
                     ("GetDC", wintypes.HDC),
                     ("DefWindowProcW", ctypes.c_ssize_t),
                     ("BeginPaint", wintypes.HDC)):
        getattr(user32, fn).restype = rest
    gdi32.CreateFontW.restype = ctypes.c_void_p
    gdi32.SelectObject.restype = ctypes.c_void_p
    gdi32.SelectObject.argtypes = [wintypes.HDC, ctypes.c_void_p]
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.CreateSolidBrush.restype = ctypes.c_void_p
    user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                ctypes.c_void_p]
    user32.SetLayeredWindowAttributes.argtypes = [
        wintypes.HWND, wintypes.DWORD, ctypes.c_byte, wintypes.DWORD]
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    ctypes.windll.kernel32.GetModuleHandleW.restype = ctypes.c_void_p

    font_name = choose_font(installed_fonts())

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    mon = MONITORINFO()
    mon.cbSize = ctypes.sizeof(MONITORINFO)
    fg = user32.GetForegroundWindow()
    handle = user32.MonitorFromWindow(fg, 2)  # nearest, else primary
    if not user32.GetMonitorInfoW(handle, ctypes.byref(mon)):
        mon.rcMonitor = wintypes.RECT(0, 0, user32.GetSystemMetrics(0),
                                      user32.GetSystemMetrics(1))
    rect = mon.rcMonitor
    mon_w, mon_h = rect.right - rect.left, rect.bottom - rect.top

    hdc = user32.GetDC(None)

    def make_font(px):
        return gdi32.CreateFontW(-px, 0, 0, 0, FW_BOLD, 0, 0, 0, 0, 0, 0,
                                 ANTIALIASED_QUALITY, 0, font_name)

    px = FONT_MAX_PX
    while True:
        hfont = make_font(px)
        old = gdi32.SelectObject(hdc, hfont)
        size = wintypes.SIZE()
        gdi32.GetTextExtentPoint32W(hdc, message, len(message),
                                    ctypes.byref(size))
        face = ctypes.create_unicode_buffer(128)
        gdi32.GetTextFaceW(hdc, 128, face)
        gdi32.SelectObject(hdc, old)
        if size.cx + 80 <= int(mon_w * 0.96) or px <= FONT_MIN_PX:
            break
        gdi32.DeleteObject(hfont)
        px = max(FONT_MIN_PX, int(px * (mon_w * 0.92) / (size.cx + 80)))
    user32.ReleaseDC(None, hdc)
    pad_x, pad_y = 40, 45
    width, height = size.cx + 2 * pad_x, size.cy + 2 * pad_y
    x = rect.left + (mon_w - width) // 2
    y = rect.top + (mon_h - height) // 2
    log.info("overlay: %r font=%r face=%r px=%d pink=%s teal=%s "
             "window=%dx%d at %d,%d monitor=%dx%d hold=%dms fade=%dms",
             message, font_name, face.value, px, PINK, TEAL,
             width, height, x, y, mon_w, mon_h, HOLD_MS, FADE_MS)

    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND,
                                 wintypes.UINT, wintypes.WPARAM,
                                 wintypes.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int),
                    ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE),
                    ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR),
                    ("lpszClassName", wintypes.LPCWSTR)]

    class PAINTSTRUCT(ctypes.Structure):
        _fields_ = [("hdc", wintypes.HDC), ("fErase", wintypes.BOOL),
                    ("rcPaint", wintypes.RECT), ("fRestore", wintypes.BOOL),
                    ("fIncUpdate", wintypes.BOOL),
                    ("rgbReserved", ctypes.c_byte * 32)]

    started = time.monotonic()

    def wndproc(hwnd, msg, wparam, lparam):
        if msg == WM_PAINT:
            ps = PAINTSTRUCT()
            dc = user32.BeginPaint(hwnd, ctypes.byref(ps))
            brush = gdi32.CreateSolidBrush(0)  # black = color key
            full = wintypes.RECT(0, 0, width, height)
            user32.FillRect(dc, ctypes.byref(full), brush)
            gdi32.DeleteObject(brush)
            gdi32.SetBkMode(dc, TRANSPARENT_BK)
            old_font = gdi32.SelectObject(dc, hfont)
            gdi32.SetTextColor(dc, _colorref(TEAL))
            for dx, dy in ((4, 4), (-2, 3), (3, -2)):
                gdi32.TextOutW(dc, pad_x + dx, pad_y + dy,
                               message, len(message))
            gdi32.SetTextColor(dc, _colorref(PINK))
            gdi32.TextOutW(dc, pad_x, pad_y, message, len(message))
            gdi32.SelectObject(dc, old_font)
            user32.EndPaint(hwnd, ctypes.byref(ps))
            return 0
        if msg == WM_TIMER:
            alpha = alpha_at(int((time.monotonic() - started) * 1000))
            if alpha <= 0:
                user32.DestroyWindow(hwnd)
            else:
                user32.SetLayeredWindowAttributes(
                    hwnd, 0, alpha, LWA_COLORKEY | LWA_ALPHA)
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    proc = WNDPROC(wndproc)
    wc = WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = ctypes.windll.kernel32.GetModuleHandleW(None)
    wc.lpszClassName = "PennyExplorerHotkeyOverlay"
    if not user32.RegisterClassW(ctypes.byref(wc)):
        log.error("overlay RegisterClassW failed %d", ctypes.get_last_error())
        return 5
    hwnd = user32.CreateWindowExW(
        WS_EX_TOPMOST | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW
        | WS_EX_LAYERED | WS_EX_NOACTIVATE,
        wc.lpszClassName, "ExplorerHotkeyOverlay", WS_POPUP,
        x, y, width, height, None, None, wc.hInstance, None)
    if not hwnd:
        log.error("overlay CreateWindowExW failed %d", ctypes.get_last_error())
        return 6
    user32.SetLayeredWindowAttributes(hwnd, 0, 255,
                                      LWA_COLORKEY | LWA_ALPHA)
    user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
    user32.UpdateWindow(hwnd)
    user32.SetTimer(hwnd, 1, 16, None)
    log.info("overlay shown hwnd=%s noactivate click-through topmost", hwnd)
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    gdi32.DeleteObject(hfont)
    log.info("overlay done after %dms",
             int((time.monotonic() - started) * 1000))
    return 0


def kill_duplicates():
    """Kill prior python instances of this exact script, never exe alone."""
    pid = os.getpid()
    ps = (
        "Get-CimInstance Win32_Process | Where-Object { "
        "$_.Name -in @('pythonw.exe','python.exe') -and $_.CommandLine "
        "-and $_.CommandLine -like '*explorer_hotkey.py*' "
        "-and $_.CommandLine -notlike '*--overlay*' "
        "-and $_.ProcessId -ne %d } | ForEach-Object { "
        "Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; "
        "$_.ProcessId }" % pid
    )
    out = subprocess.run(
        [POWERSHELL_EXE, "-NoProfile", "-NonInteractive", "-Command", ps],
        capture_output=True, text=True, timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    log.info("duplicate sweep killed pids: %r", out.stdout.strip())
    time.sleep(0.5)


def ensure_autostart():
    import winreg
    script = os.path.abspath(__file__)
    value = '"%s" "%s"' % (sys.executable, script)
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0, winreg.KEY_SET_VALUE,
    )
    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, value)
    winreg.CloseKey(key)
    log.info("autostart HKCU Run %s = %s", APP_NAME, value)
    return value


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if sys.platform != "win32":
        print("Windows only")
        return 2
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(AUMID)
    except Exception:
        log.warning("could not set AppUserModelID", exc_info=True)
    if "--overlay" in argv:
        try:
            return run_overlay(argv[argv.index("--overlay") + 1])
        except Exception:
            log.error("overlay crash:\n%s", traceback.format_exc())
            return 7
    if "--simulate-hotkey" in argv:
        result = handle_hotkey({})
        print(result)
        return 0
    if "--simulate-password-hotkey" in argv:
        # Test hook: --passwords-file <dummy path> overrides the real
        # file so tests never touch Penny's passwords.txt values.
        path = PASSWORDS_PATH
        if "--passwords-file" in argv:
            path = argv[argv.index("--passwords-file") + 1]
        result = handle_password_hotkey(
            {}, reader=lambda: read_special(path))
        print(result)
        return 0
    kill_duplicates()
    ensure_autostart()
    if not user32.RegisterHotKey(
        None, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, VK_7
    ):
        err = ctypes.get_last_error()
        log.error("RegisterHotKey Ctrl+Shift+7 FAILED win32 error %d "
                  "(1409 means already registered)", err)
        return 3
    if not user32.RegisterHotKey(
        None, PASSWORD_HOTKEY_ID,
        MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, VK_8
    ):
        err = ctypes.get_last_error()
        log.error("RegisterHotKey Ctrl+Shift+8 FAILED win32 error %d "
                  "(1409 means already registered)", err)
        user32.UnregisterHotKey(None, HOTKEY_ID)
        return 3
    log.info("ExplorerHotkey v%d pid=%d exe=%s script=%s", VERSION,
             os.getpid(), sys.executable, os.path.abspath(__file__))
    log.info("RegisterHotKey Ctrl+Shift+7 SUCCESS; manual only, "
             "automatic watchdog not running; fading overlay on")
    log.info("RegisterHotKey Ctrl+Shift+8 SUCCESS; types special= "
             "from passwords.txt, read fresh per press, no clipboard")
    state = {}
    msg = wintypes.MSG()
    try:
        while True:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret in (0, -1):
                log.error("GetMessageW returned %s, exiting", ret)
                return 4
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                try:
                    handle_hotkey(state)
                except Exception:
                    log.error("hotkey handler crash:\n%s",
                              traceback.format_exc())
            elif (msg.message == WM_HOTKEY
                    and msg.wParam == PASSWORD_HOTKEY_ID):
                try:
                    handle_password_hotkey(state)
                except Exception:
                    log.error("password hotkey handler crash:\n%s",
                              traceback.format_exc())
    finally:
        user32.UnregisterHotKey(None, HOTKEY_ID)
        user32.UnregisterHotKey(None, PASSWORD_HOTKEY_ID)


if __name__ == "__main__":
    sys.exit(main())
