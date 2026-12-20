"""Import an Ace/Chromium passwords CSV export into passwords.txt.

passwords.txt stays name=value, one entry per line, # comments and
blank lines preserved. The special= entry (Ctrl+Shift+8) is never
touched. Imported accounts are keyed hostname|username, for example:

    accounts.google.com|someone@example.com=Dummy-Value-123!

Lines split on the FIRST = only, so passwords containing = survive
intact. Output is counts only: no usernames, no hostnames, no values
are ever printed or logged.

Usage:
    py -3.10 import_passwords_csv.py <export.csv>            (dry run)
    py -3.10 import_passwords_csv.py <export.csv> --apply

Dry run is the default and writes nothing. --apply makes a
timestamped backup of passwords.txt, then writes atomically
(temp file in the same folder + os.replace).
"""

import argparse
import csv
import os
import sys
import time
from urllib.parse import urlparse

DEFAULT_PASSWORDS_PATH = r"C:\Users\llm_development\passwords.txt"
IMPORT_HEADER = "# --- imported accounts (hostname|username) ---"

# Chromium/Ace export header is name,url,username,password. Accept
# the common variants other Chromium forks and managers emit.
HEADER_ALIASES = {
    "name": ("name", "site", "title", "account"),
    "url": ("url", "origin", "website", "web site", "login_uri", "uri"),
    "username": ("username", "user name", "user", "login", "email",
                 "login_username"),
    "password": ("password", "pass", "login_password"),
}


def _clean_key_part(text):
    """Make one key part safe: no |, =, or line breaks inside a key."""
    return (text.strip()
            .replace("|", "%7C")
            .replace("=", "%3D")
            .replace("\r", "")
            .replace("\n", ""))


def hostname_from(url, name):
    """Hostname from the url column, falling back to the name column."""
    url = (url or "").strip()
    if url:
        parsed = urlparse(url if "://" in url else "//" + url)
        host = parsed.hostname
        if host:
            return host.lower()
    fallback = (name or "").strip().lower()
    # Name column is usually a bare host; if it looks like a URL,
    # pull the host out of it the same way.
    if "://" in fallback or "/" in fallback:
        parsed = urlparse(
            fallback if "://" in fallback else "//" + fallback)
        if parsed.hostname:
            return parsed.hostname.lower()
    return fallback


def make_key(host, username):
    return _clean_key_part(host) + "|" + _clean_key_part(username)


def read_csv_rows(path):
    """Return (entries, skipped). entries: key -> password, last wins.

    Duplicate keys inside the CSV count as skipped (the later row
    wins). Rows missing host, username, or password count as skipped.
    Values are returned to the caller only, never printed.
    """
    entries = {}
    skipped = 0
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return entries, skipped

    header = [cell.strip().lower() for cell in rows[0]]
    columns = {}
    for field, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in header:
                columns[field] = header.index(alias)
                break
    if "password" in columns and "username" in columns:
        data_rows = rows[1:]
    else:
        # No recognizable header: assume Chromium order
        # name,url,username,password and treat every row as data.
        columns = {"name": 0, "url": 1, "username": 2, "password": 3}
        data_rows = rows

    def cell(row, field):
        idx = columns.get(field)
        if idx is None or idx >= len(row):
            return ""
        return row[idx]

    for row in data_rows:
        password = cell(row, "password")
        username = cell(row, "username").strip()
        host = hostname_from(cell(row, "url"), cell(row, "name"))
        if not password or not username or not host:
            skipped += 1
            continue
        key = make_key(host, username)
        if key.lower() in entries:
            skipped += 1
        entries[key.lower()] = (key, password)
    return entries, skipped


def parse_passwords_lines(lines):
    """Map lowercased key -> (line index, key as written, value)."""
    found = {}
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        key = name.strip()
        if key:
            found[key.lower()] = (idx, key, value.strip())
    return found


def plan_import(lines, entries):
    """Return (new_lines, counts). Pure: no I/O, no printing."""
    existing = parse_passwords_lines(lines)
    new_lines = list(lines)
    counts = {"added": 0, "updated": 0, "unchanged": 0}
    appends = []
    for lowered, (key, password) in entries.items():
        if lowered in existing:
            idx, written_key, old_value = existing[lowered]
            if old_value == password:
                counts["unchanged"] += 1
            else:
                ending = "\n" if new_lines[idx].endswith("\n") else ""
                new_lines[idx] = written_key + "=" + password + ending
                counts["updated"] += 1
        else:
            appends.append(key + "=" + password + "\n")
            counts["added"] += 1
    if appends:
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines[-1] += "\n"
        if not any(line.strip() == IMPORT_HEADER for line in new_lines):
            new_lines.append(IMPORT_HEADER + "\n")
        new_lines.extend(appends)
    return new_lines, counts


def apply_import(passwords_path, new_lines):
    """Backup, then atomic write. Returns the backup path or None."""
    backup_path = None
    if os.path.exists(passwords_path):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup_path = passwords_path + ".bak-" + stamp
        suffix = 1
        while os.path.exists(backup_path):
            suffix += 1
            backup_path = passwords_path + ".bak-" + stamp + "-" + str(suffix)
        with open(passwords_path, "rb") as src:
            data = src.read()
        with open(backup_path, "wb") as dst:
            dst.write(data)
    folder = os.path.dirname(os.path.abspath(passwords_path))
    tmp_path = os.path.join(
        folder, ".passwords-import-" + str(os.getpid()) + ".tmp")
    with open(tmp_path, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(new_lines)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, passwords_path)
    return backup_path


def run(csv_path, passwords_path, apply):
    entries, skipped = read_csv_rows(csv_path)
    if os.path.exists(passwords_path):
        with open(passwords_path, "r", encoding="utf-8-sig",
                  newline="") as fh:
            lines = fh.readlines()
    else:
        lines = []
    new_lines, counts = plan_import(lines, entries)
    counts["skipped"] = skipped
    changed = counts["added"] + counts["updated"]
    backup_path = None
    if apply and changed:
        backup_path = apply_import(passwords_path, new_lines)
    return counts, backup_path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Import Ace/Chromium passwords CSV into "
                    "passwords.txt (hostname|username keys). "
                    "Dry run unless --apply.")
    parser.add_argument("csv_path", help="path to the exported CSV")
    parser.add_argument("--passwords-file",
                        default=DEFAULT_PASSWORDS_PATH,
                        help="passwords.txt path (default: %(default)s)")
    parser.add_argument("--apply", action="store_true",
                        help="actually write (default is dry run)")
    args = parser.parse_args(argv)

    if not os.path.isfile(args.csv_path):
        print("error: CSV file not found")
        return 2
    counts, backup_path = run(args.csv_path, args.passwords_file,
                              args.apply)
    mode = "applied" if args.apply else "dry run (nothing written)"
    print("mode: " + mode)
    print("added: %d" % counts["added"])
    print("updated: %d" % counts["updated"])
    print("unchanged: %d" % counts["unchanged"])
    print("skipped: %d" % counts["skipped"])
    if backup_path:
        print("backup: " + backup_path)
    if not args.apply and (counts["added"] or counts["updated"]):
        print("re-run with --apply to write")
    return 0


if __name__ == "__main__":
    sys.exit(main())
