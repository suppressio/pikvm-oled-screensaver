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


if __name__ == "__main__":
    unittest.main()
