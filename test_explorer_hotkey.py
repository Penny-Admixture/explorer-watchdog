import unittest

import explorer_hotkey as h


class HotkeyTests(unittest.TestCase):
    def test_shell_present_tray(self):
        self.assertTrue(h.shell_present(
            lambda n: 123 if n == "Shell_TrayWnd" else 0))

    def test_shell_present_progman(self):
        self.assertTrue(h.shell_present(
            lambda n: 456 if n == "Progman" else 0))

    def test_shell_absent(self):
        self.assertFalse(h.shell_present(lambda n: 0))

    def test_present_is_noop(self):
        calls = []
        self.assertEqual("noop", h.handle_hotkey(
            {}, now=100.0, present=True,
            launcher=lambda: calls.append(1)))
        self.assertEqual([], calls)

    def test_absent_launches_once(self):
        calls = []
        state = {}
        self.assertEqual("launched", h.handle_hotkey(
            state, now=100.0, present=False,
            launcher=lambda: calls.append(h.EXPLORER_EXE)))
        self.assertEqual([r"C:\Windows\explorer.exe"], calls)

    def test_debounce(self):
        calls = []
        state = {"last_launch": 100.0}
        self.assertEqual("debounced", h.handle_hotkey(
            state, now=102.0, present=False,
            launcher=lambda: calls.append(1)))
        self.assertEqual([], calls)

    def test_hotkey_constants(self):
        self.assertEqual(0x37, h.VK_7)
        self.assertEqual(0x0002, h.MOD_CONTROL)
        self.assertEqual(0x0004, h.MOD_SHIFT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
