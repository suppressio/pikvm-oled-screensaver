import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import oled_manager

CONF = """\
# comment
info_time = 15

[general]
night_off = 22:30

[rotate]
matrix = 90
maze = 180
starfield = 270
rain_grid = 0
invaders = 45
night_off = 01:00
"""


class ConfigTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "oled-screensaver.conf"
        self.path.write_text(CONF)


class ReadConfigTest(ConfigTestCase):
    def test_keys_before_any_section_and_in_general(self):
        read = oled_manager.read_config
        self.assertEqual(read("info_time", path=self.path), "15")
        self.assertEqual(read("night_off", path=self.path), "22:30")

    def test_other_sections_do_not_leak_into_general(self):
        self.assertEqual(oled_manager.read_config("matrix", "none", path=self.path), "none")

    def test_missing_file_gives_default(self):
        missing = self.path.with_name("missing.conf")
        self.assertEqual(oled_manager.read_config("info_time", 60, path=missing), 60)


class RotationTest(ConfigTestCase):
    def test_degrees_become_luma_steps(self):
        rot = oled_manager.rotation
        self.assertEqual(rot("matrix", path=self.path), 1)
        self.assertEqual(rot("maze", path=self.path), 2)
        self.assertEqual(rot("starfield", path=self.path), 3)
        self.assertEqual(rot("rain_grid", path=self.path), 0)

    def test_missing_or_invalid_is_zero(self):
        rot = oled_manager.rotation
        self.assertEqual(rot("orbiting_dots", path=self.path), 0)
        self.assertEqual(rot("invaders", path=self.path), 0)


    def test_non_numeric_is_zero(self):
        self.path.write_text("[rotate]\nmatrix = up\n")
        self.assertEqual(oled_manager.rotation("matrix", path=self.path), 0)

    def test_section_name_ignores_case_and_spaces(self):
        self.path.write_text("[ Rotate ]\nmatrix = 180\n")
        self.assertEqual(oled_manager.rotation("matrix", path=self.path), 2)


class CheckConfigTest(ConfigTestCase):
    def test_valid_file_has_no_warnings(self):
        self.assertEqual(oled_manager.check_config(self.path), [])

    def test_unknown_section_and_old_rotate_syntax_are_reported(self):
        self.path.write_text("matrix_rotate = 2\n[display]\ninfo_time = 15\n")
        warnings = oled_manager.check_config(self.path)
        self.assertEqual(len(warnings), 2)
        self.assertIn("matrix_rotate", warnings[0])
        self.assertIn("[display]", warnings[1])

    def test_missing_file_has_no_warnings(self):
        self.assertEqual(oled_manager.check_config(self.path.with_name("missing.conf")), [])


class InlineCommentTest(ConfigTestCase):
    def test_inline_comment_is_ignored(self):
        self.path.write_text("info_time = 15  # seconds\n[rotate]\nmatrix = 270 # up\n")
        self.assertEqual(oled_manager.read_config("info_time", path=self.path), "15")
        self.assertEqual(oled_manager.rotation("matrix", path=self.path), 3)

    def test_comment_after_a_section_header(self):
        self.path.write_text("[rotate]  # degrees\nmatrix = 180\n")
        self.assertEqual(oled_manager.rotation("matrix", path=self.path), 2)
        self.assertEqual(oled_manager.check_config(self.path), [])

    def test_tab_before_comment(self):
        self.path.write_text("info_time = 15\t# s\n")
        self.assertEqual(oled_manager.read_config("info_time", path=self.path), "15")


class TypedConfigTest(ConfigTestCase):
    def read(self, func, text, *args):
        self.path.write_text(text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            value = func(*args, path=self.path)
        return value, out.getvalue()

    def test_valid_int(self):
        value, log = self.read(oled_manager.config_int, "info_time = 15\n", "info_time", 60, 1, 3600)
        self.assertEqual((value, log), (15, ""))

    def test_invalid_int_uses_default_and_warns(self):
        for text in ("info_time = abc\n", "info_time = -5\n", "info_time = 99999\n"):
            value, log = self.read(oled_manager.config_int, text, "info_time", 60, 1, 3600)
            self.assertEqual(value, 60, text)
            self.assertIn("info_time", log)

    def test_missing_int_uses_default_silently(self):
        value, log = self.read(oled_manager.config_int, "", "info_time", 60, 1, 3600)
        self.assertEqual((value, log), (60, ""))

    def test_valid_time(self):
        value, log = self.read(oled_manager.config_time, "night_on = 7:00\n", "night_on", "07:00")
        self.assertEqual((value, log), ("7:00", ""))

    def test_invalid_time_uses_default_and_warns(self):
        for text in ("night_on = 7\n", "night_on = 7.00\n", "night_on = 25:00\n", "night_on = 7:61\n",
                     "night_on = \uff17:00\n"):
            value, log = self.read(oled_manager.config_time, text, "night_on", "07:00")
            self.assertEqual(value, "07:00", text)
            self.assertIn("night_on", log)


if __name__ == "__main__":
    unittest.main()
