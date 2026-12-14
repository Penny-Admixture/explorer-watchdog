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
            launcher=lambda: calls.append(1), overlay=lambda m: None))
        self.assertEqual([], calls)

    def test_absent_launches_once(self):
        calls = []
        state = {}
        self.assertEqual("launched", h.handle_hotkey(
            state, now=100.0, present=False,
            launcher=lambda: calls.append(h.EXPLORER_EXE), overlay=lambda m: None))
        self.assertEqual([r"C:\Windows\explorer.exe"], calls)

    def test_debounce(self):
        calls = []
        state = {"last_launch": 100.0}
        self.assertEqual("debounced", h.handle_hotkey(
            state, now=102.0, present=False,
            launcher=lambda: calls.append(1), overlay=lambda m: None))
        self.assertEqual([], calls)

    def test_hotkey_constants(self):
        self.assertEqual(0x37, h.VK_7)
        self.assertEqual(0x0002, h.MOD_CONTROL)
        self.assertEqual(0x0004, h.MOD_SHIFT)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class OverlayTests(unittest.TestCase):
    def test_messages_exact_and_ascii(self):
        self.assertEqual("Ctrl+Shift+7 - Explorer already running",
                         h.MESSAGES["noop"])
        self.assertEqual("Ctrl+Shift+7 - Explorer restart",
                         h.MESSAGES["launched"])
        self.assertEqual(
            "Ctrl+Shift+7 - Explorer restart already requested",
            h.MESSAGES["debounced"])
        for m in h.MESSAGES.values():
            m.encode("ascii")

    def test_overlay_called_for_every_result(self):
        seen = []
        h.handle_hotkey({}, now=1.0, present=True, overlay=seen.append)
        h.handle_hotkey({}, now=100.0, present=False,
                        launcher=lambda: None, overlay=seen.append)
        h.handle_hotkey({"last_launch": 100.0}, now=101.0, present=False,
                        launcher=lambda: None, overlay=seen.append)
        self.assertEqual([h.MESSAGES["noop"], h.MESSAGES["launched"],
                          h.MESSAGES["debounced"]], seen)

    def test_font_preference_and_fallback(self):
        self.assertEqual("Better Together Script", h.choose_font(
            ["Segoe Script", "better together script"]))
        self.assertEqual("Brownie Girly", h.choose_font(
            ["Segoe Script", "Brownie Girly"]))
        self.assertEqual("Segoe Script", h.choose_font(["Arial"]))

    def test_fade_timing(self):
        self.assertEqual(255, h.alpha_at(0))
        self.assertEqual(255, h.alpha_at(h.HOLD_MS))
        mid = h.alpha_at(h.HOLD_MS + h.FADE_MS // 2)
        self.assertTrue(100 < mid < 155)
        self.assertEqual(0, h.alpha_at(h.HOLD_MS + h.FADE_MS))
        self.assertEqual(0, h.alpha_at(99999))

    def test_overlay_window_styles(self):
        self.assertEqual(0x08000000, h.WS_EX_NOACTIVATE)
        self.assertEqual(0x00000020, h.WS_EX_TRANSPARENT)
        self.assertEqual(0x00080000, h.WS_EX_LAYERED)
        self.assertEqual(0x00000080, h.WS_EX_TOOLWINDOW)
