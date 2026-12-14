# PLAN

Unit 1 (2026-12-14): manual Ctrl+Shift+7 global hotkey only.
Independent RegisterHotKey process, Shell_TrayWnd/Progman check,
no-op if shell present, launch C:\Windows\explorer.exe once with
five second debounce if absent, HKCU autostart, disk log, duplicate
kill by python exe plus script command line, unit tests.
Automatic watchdog from Build 1 stays disabled in this unit.
