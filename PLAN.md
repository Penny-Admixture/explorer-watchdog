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

Unit 3 (2026-12-20): Ctrl+Shift+8 special password typer in the
same independent RegisterHotKey process. Reads special= from
C:\Users\llm_development\passwords.txt fresh per press
(name=value, # comments, api-keys.txt format), types via SendInput
unicode (never clipboard), waits for modifier release, 0.5 s
debounce, pink cursive overlay without showing the value, log
timestamps/outcomes only. Missing file or entry types nothing and
says so in the overlay. No template file is created.

Unit 4 (2026-12-20): Ace/Chromium passwords CSV importer,
import_passwords_csv.py in the same repo. hostname|username keys,
special= untouched, comments/order preserved, dedupe by key,
update-in-place on changed password, append new, dry run default,
--apply with timestamped backup + atomic write, counts-only output
(no usernames or values ever printed), dummy-only tests.
