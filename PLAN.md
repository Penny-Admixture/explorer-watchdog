# PLAN

Unit 1 (2026-12-14): manual Ctrl+Shift+7 global hotkey only.
Independent RegisterHotKey process, Shell_TrayWnd/Progman check,
no-op if shell present, launch C:\Windows\explorer.exe once with
five second debounce if absent, HKCU autostart, disk log, duplicate
kill by python exe plus script command line, unit tests.
Automatic watchdog from Build 1 stays disabled in this unit.

Unit 2 (2026-12-14): fading overlay confirmation on every press.
Child of the independent hotkey process, pure Win32 layered window,
topmost, color-key transparent, click-through, no-activate, tool
window. Large pink Better Together Script cursive with teal shadow,
1100 ms hold plus 700 ms fade. Messages for noop, launched, and
debounced. Automatic watchdog stays disabled.
