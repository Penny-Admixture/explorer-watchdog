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

## Ctrl+Shift+8 - special password typer (Unit 3, 2026-12-20)

Ctrl+Shift+8 types the special= entry from
C:\Users\llm_development\passwords.txt at the cursor, replacing the
Notepad copy-paste dance. The file format matches api-keys.txt: one
name=value line per entry, blank lines and # comments ignored.
Example with a dummy value:

    # passwords.txt - one name=value per line
    special=Dummy-Value-123!
    other-account=whatever

The file is read fresh on every press, so edits take effect
immediately with no restart. Typing uses SendInput unicode, never
the clipboard, so clipboard contents and history are untouched. It
waits for Ctrl/Shift/8 to be released before typing, debounces
repeat presses for half a second, and the pink cursive overlay
confirms without ever showing the value: "Ctrl+Shift+8 - special
inserted", "Ctrl+Shift+8 - passwords.txt missing", or
"Ctrl+Shift+8 - no special entry". The log records timestamps and
outcomes only, never the value or its length.

If passwords.txt does not exist, nothing is typed and the overlay
says so. Create the file yourself at the path above with your real
special= line; no template is created for you, so a fake value can
never be typed as a password.

Stop/uninstall: kill the pythonw.exe process running
explorer_hotkey.py (Task Manager, or Stop-Process by command-line
match), and delete the HKCU Run value ExplorerHotkey to stop
autostart. That removes both Ctrl+Shift+7 and Ctrl+Shift+8.

## Importing an Ace/Chromium passwords CSV (2026-12-20)

import_passwords_csv.py merges a browser passwords export
(name,url,username,password) into passwords.txt. Imported accounts
are keyed hostname|username, because one site has many accounts:

    accounts.google.com|someone@example.com=Dummy-Value-123!

Lines split on the first = only, so passwords containing = survive.
Existing comments, order, and the special= entry are preserved.
Same key with a changed password updates in place; new keys append
under an imported-accounts comment. Output is counts only
(added/updated/unchanged/skipped); usernames and values are never
printed. Dry run is the default; --apply writes, after making a
timestamped passwords.txt.bak-YYYYMMDD-HHMMSS backup, atomically.

    cd C:\Users\llm_development\explorer-watchdog
    py -3.10 import_passwords_csv.py "C:\path\to\export.csv"
    py -3.10 import_passwords_csv.py "C:\path\to\export.csv" --apply

Tests: test_import_passwords_csv.py (dummy values only).
