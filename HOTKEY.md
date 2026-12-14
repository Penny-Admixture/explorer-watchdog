# Explorer hotkey

Ctrl+Shift+7 relaunches the Windows shell if Shell_TrayWnd and
Progman are both absent. If either exists it logs a no-op and opens
nothing. explorer_hotkey.py is an independent RegisterHotKey
process, not a shortcut dispatched by Explorer. Manual only: it
does not poll and does not kill Explorer. Log: explorer-hotkey.log.
Autostart: HKCU Run value ExplorerHotkey, absolute pythonw and
script paths. Tests: test_explorer_hotkey.py.

Overlay (Unit 2): every press pops large pink cursive text with a
teal shadow, centered on the foreground monitor, transparent,
click-through, no focus steal, no taskbar button, 1100 ms hold then
700 ms fade. Font Better Together Script (installed, exact GDI face
match), fallbacks Brownie Girly, Cute Love Story, Lovely Day, Heather
Script Two, Segoe Script. Text: "Ctrl+Shift+7 - Explorer already
running", "Ctrl+Shift+7 - Explorer restart", or "Ctrl+Shift+7 -
Explorer restart already requested".
