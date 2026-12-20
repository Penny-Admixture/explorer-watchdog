"""Tests for import_passwords_csv. Dummy values only, always."""

import os
import tempfile
import unittest

import import_passwords_csv as imp

CSV_BASIC = (
    "name,url,username,password\n"
    "accounts.google.com,https://accounts.google.com,"
    "dummy.one@example.com,Dummy-Pass-1!\n"
    "accounts.google.com,https://accounts.google.com,"
    "dummy.two@example.com,Dummy-Pass-2!\n"
    "example.com,https://example.com/login,dummyuser,"
    '"Dummy,Quoted=Pass"\n'
)

PASSWORDS_BASIC = (
    "# my passwords\n"
    "special=Dummy-Special-123!\n"
    "\n"
    "example.com|dummyuser=Old-Dummy-Pass\n"
)


class ImporterTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.csv_path = os.path.join(self.dir, "export.csv")
        self.pw_path = os.path.join(self.dir, "passwords.txt")

    def write(self, path, text, encoding="utf-8"):
        with open(path, "w", encoding=encoding, newline="") as fh:
            fh.write(text)

    def read_pw(self):
        with open(self.pw_path, "r", encoding="utf-8") as fh:
            return fh.read()

    def test_dry_run_writes_nothing(self):
        self.write(self.csv_path, CSV_BASIC)
        self.write(self.pw_path, PASSWORDS_BASIC)
        counts, backup = imp.run(self.csv_path, self.pw_path, False)
        self.assertEqual(counts["added"], 2)
        self.assertEqual(counts["updated"], 1)
        self.assertEqual(counts["unchanged"], 0)
        self.assertEqual(counts["skipped"], 0)
        self.assertIsNone(backup)
        self.assertEqual(self.read_pw(), PASSWORDS_BASIC)

    def test_apply_preserves_special_comments_and_equals(self):
        self.write(self.csv_path, CSV_BASIC)
        self.write(self.pw_path, PASSWORDS_BASIC)
        counts, backup = imp.run(self.csv_path, self.pw_path, True)
        text = self.read_pw()
        self.assertIn("# my passwords\n", text)
        self.assertIn("special=Dummy-Special-123!\n", text)
        self.assertIn(
            "accounts.google.com|dummy.one@example.com=Dummy-Pass-1!\n",
            text)
        self.assertIn(
            "accounts.google.com|dummy.two@example.com=Dummy-Pass-2!\n",
            text)
        # Updated in place, password containing = and , survives.
        self.assertIn("example.com|dummyuser=Dummy,Quoted=Pass\n", text)
        self.assertNotIn("Old-Dummy-Pass", text)
        self.assertIsNotNone(backup)
        with open(backup, "r", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), PASSWORDS_BASIC)

    def test_second_apply_is_all_unchanged(self):
        self.write(self.csv_path, CSV_BASIC)
        self.write(self.pw_path, PASSWORDS_BASIC)
        imp.run(self.csv_path, self.pw_path, True)
        counts, backup = imp.run(self.csv_path, self.pw_path, True)
        self.assertEqual(counts["added"], 0)
        self.assertEqual(counts["updated"], 0)
        self.assertEqual(counts["unchanged"], 3)
        self.assertIsNone(backup)

    def test_bom_and_header_variants(self):
        self.write(self.csv_path,
                   "Site,Origin,Login,Password\n"
                   "example.org,https://example.org,dummy,Dummy-9\n",
                   encoding="utf-8-sig")
        self.write(self.pw_path, "special=Dummy-Special-123!\n")
        counts, _ = imp.run(self.csv_path, self.pw_path, True)
        self.assertEqual(counts["added"], 1)
        self.assertIn("example.org|dummy=Dummy-9\n", self.read_pw())

    def test_no_header_chromium_order(self):
        self.write(self.csv_path,
                   "example.net,https://example.net,dummy,Dummy-8\n")
        self.write(self.pw_path, "special=Dummy-Special-123!\n")
        counts, _ = imp.run(self.csv_path, self.pw_path, True)
        self.assertEqual(counts["added"], 1)
        self.assertIn("example.net|dummy=Dummy-8\n", self.read_pw())

    def test_hostname_fallback_to_name(self):
        self.write(self.csv_path,
                   "name,url,username,password\n"
                   "fallback.example,,dummy,Dummy-7\n")
        self.write(self.pw_path, "special=Dummy-Special-123!\n")
        imp.run(self.csv_path, self.pw_path, True)
        self.assertIn("fallback.example|dummy=Dummy-7\n", self.read_pw())

    def test_skips_and_csv_duplicates(self):
        self.write(self.csv_path,
                   "name,url,username,password\n"
                   "a.example,https://a.example,dummy,First-Dummy\n"
                   "a.example,https://a.example,dummy,Second-Dummy\n"
                   "b.example,https://b.example,,No-User-Dummy\n"
                   "c.example,https://c.example,dummy,\n")
        self.write(self.pw_path, "special=Dummy-Special-123!\n")
        counts, _ = imp.run(self.csv_path, self.pw_path, True)
        self.assertEqual(counts["added"], 1)
        self.assertEqual(counts["skipped"], 3)
        self.assertIn("a.example|dummy=Second-Dummy\n", self.read_pw())

    def test_missing_passwords_file_created_on_apply(self):
        self.write(self.csv_path, CSV_BASIC)
        counts, backup = imp.run(self.csv_path, self.pw_path, True)
        self.assertEqual(counts["added"], 3)
        self.assertIsNone(backup)
        self.assertIn("special=", "special=")  # no special invented
        self.assertNotIn("special=", self.read_pw())


if __name__ == "__main__":
    unittest.main()
