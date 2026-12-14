"""Manual Ctrl+Shift+7 hotkey to relaunch the Windows shell.

Independent of Explorer: this process registers a real global hotkey with
RegisterHotKey and runs its own message loop, so it still works when the
taskbar is gone. Manual only. It never kills Explorer and never polls.

Behavior on Ctrl+Shift+7:
  * Shell_TrayWnd or Progman exists: log a no-op, open nothing.
  * Both absent: launch C:\\Windows\\explorer.exe exactly once, with a
    five second debounce against repeated presses.
Process-name existence is not used as shell proof, because folder-window
explorer.exe processes can survive a dead shell.
"""

import ctypes
import logging
import os
import subprocess
import sys
import time
import traceback
from ctypes import wintypes

VERSION = 2
APP_NAME = "ExplorerHotkey"
AUMID = "PennyAdmixture.ExplorerWatchdog.Hotkey"
EXPLORER_EXE = r"C:\Windows\explorer.exe"
POWERSHELL_EXE = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
DEBOUNCE_S = 5.0
HOTKEY_ID = 1
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
VK_7 = 0x37
WM_HOTKEY = 0x0312

user32 = ctypes.windll.user32 if sys.platform == "win32" else None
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


def handle_hotkey(state, now=None, present=None, launcher=None):
    """One hotkey press. Returns launched, noop, or debounced."""
    now = time.monotonic() if now is None else now
    present = shell_present() if present is None else present
    launcher = launch_shell if launcher is None else launcher
    if present:
        log.info("Ctrl+Shift+7: shell present, no-op, nothing opened")
        return "noop"
    if now - state.get("last_launch", -1e9) < DEBOUNCE_S:
        log.info("Ctrl+Shift+7: shell absent but debounced")
        return "debounced"
    state["last_launch"] = now
    launcher()
    log.info("Ctrl+Shift+7: shell launch issued")
    return "launched"


def kill_duplicates():
    """Kill prior python instances of this exact script, never exe alone."""
    pid = os.getpid()
    ps = (
        "Get-CimInstance Win32_Process | Where-Object { "
        "$_.Name -in @('pythonw.exe','python.exe') -and $_.CommandLine "
        "-and $_.CommandLine -like '*explorer_hotkey.py*' "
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
    if "--simulate-hotkey" in argv:
        result = handle_hotkey({})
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
    log.info("ExplorerHotkey v%d pid=%d exe=%s script=%s", VERSION,
             os.getpid(), sys.executable, os.path.abspath(__file__))
    log.info("RegisterHotKey Ctrl+Shift+7 SUCCESS; manual only, "
             "automatic watchdog not running")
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
    finally:
        user32.UnregisterHotKey(None, HOTKEY_ID)


if __name__ == "__main__":
    sys.exit(main())
