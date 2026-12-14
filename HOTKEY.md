# Explorer hotkey

Ctrl+Shift+7 relaunches the Windows shell if Shell_TrayWnd and
Progman are both absent. If either exists it logs a no-op and opens
nothing. explorer_hotkey.py is an independent RegisterHotKey
process, not a shortcut dispatched by Explorer. Manual only: it
does not poll and does not kill Explorer. Log: explorer-hotkey.log.
Autostart: HKCU Run value ExplorerHotkey, absolute pythonw and
script paths. Tests: test_explorer_hotkey.py.
