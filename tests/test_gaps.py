"""Tests for code paths that had none (#15)."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import oled_manager
from tests.test_dim import DimTestCase
from tests.test_night import OledTestCase


class MorningTest(OledTestCase):
    def test_day_info_screen_gets_contrast_day(self):
        # The morning after a dim night is covered in three links: DimMainLoopTest (the next
        # cycle has dim=False), DimCycleTest.test_day_cycle_does_not_dim, and this test.
        with mock.patch.object(oled_manager, "set_contrast") as set_contrast, \
             mock.patch.object(oled_manager, "dim_phase_start") as dim_phase_start:
            oled_manager.start_info()
        set_contrast.assert_called_once_with(oled_manager.CONTRAST_DAY)
        dim_phase_start.assert_not_called()


class DaemonReloadTest(DimTestCase):
    def test_reload_after_writing_and_after_deleting_the_dropin(self):
        seen = []
        oled_manager.os.system.side_effect = lambda cmd: seen.append((cmd, oled_manager.DROPIN.exists()))
        with mock.patch.object(oled_manager, "systemctl_show_exec_start",
                               return_value="{ argv[]=/usr/bin/kvmd-oled ; }"):
            oled_manager.install_night_dropin(0)
        oled_manager.remove_night_dropin()
        self.assertEqual(seen, [("systemctl daemon-reload", True), ("systemctl daemon-reload", False)])


class SignalHandlerTest(DimTestCase):
    def test_exit_stops_everything_and_removes_the_dropin(self):
        events = []
        with mock.patch.object(oled_manager, "stop_info", lambda: events.append("stop_info")), \
             mock.patch.object(oled_manager, "stop_screensaver", lambda: events.append("stop_screensaver")), \
             mock.patch.object(oled_manager, "remove_night_dropin", lambda: events.append("remove_dropin")), \
             mock.patch.object(oled_manager, "set_contrast") as set_contrast, \
             mock.patch("builtins.exit", side_effect=SystemExit) as exit_:
            with self.assertRaises(SystemExit):
                oled_manager.signal_handler(15, None)
        self.assertEqual(events, ["stop_info", "stop_screensaver", "remove_dropin"])
        set_contrast.assert_called_once_with(oled_manager.CONTRAST_DAY)
        exit_.assert_called_once_with(0)


class DimPhaseOrderTest(DimTestCase):
    def test_sleeps_before_each_write(self):
        events = []
        oled_manager.time.sleep.side_effect = lambda s: events.append("sleep")
        with mock.patch.object(oled_manager, "apply_dim", lambda: events.append("dim")):
            oled_manager.dim_phase_start()
        self.assertEqual(events, ["sleep", "dim"] * int(oled_manager.DIM_WINDOW / oled_manager.DIM_STEP))


class StopScreensaverKillTest(OledTestCase):
    def test_kills_the_animation_when_terminate_times_out(self):
        process = mock.Mock()
        process.wait.side_effect = subprocess.TimeoutExpired("python3", 5)
        oled_manager.current_screensaver = process
        self.addCleanup(setattr, oled_manager, "current_screensaver", None)
        oled_manager.stop_screensaver()
        process.kill.assert_called_once()
        self.assertIsNone(oled_manager.current_screensaver)
        self.assertIn("clear", self.dev.calls)


class ExecStartMoreTest(unittest.TestCase):
    def test_several_arguments(self):
        show = "{ path=/usr/bin/kvmd-oled ; argv[]=/usr/bin/kvmd-oled --clear-on-exit --interval=3 ; ignore_errors=no ; }"
        self.assertEqual(oled_manager.exec_start_argv(show), "/usr/bin/kvmd-oled --clear-on-exit --interval=3")

    def test_systemd_prefix_is_not_in_argv(self):
        # ExecStart=-/usr/bin/kvmd-oled: systemctl show reports the prefix as ignore_errors, not in argv[]
        show = "{ path=/usr/bin/kvmd-oled ; argv[]=/usr/bin/kvmd-oled ; ignore_errors=yes ; }"
        self.assertEqual(oled_manager.exec_start_argv(show), "/usr/bin/kvmd-oled")


class DuplicateNightModeTest(unittest.TestCase):
    def test_first_value_is_used_and_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.conf"
            path.write_text("night_mode = dim\nnight_mode = y\n")
            self.assertEqual(oled_manager.check_config(path), [])
            self.assertEqual(oled_manager.read_config("night_mode", path=path), "dim")


if __name__ == "__main__":
    unittest.main()
