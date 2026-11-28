import tempfile
import unittest
from pathlib import Path
from unittest import mock

import oled_ctl
import oled_manager
from tests.test_night import FakeDevice, FakeProcess

SHOW = (
    "{ path=/usr/bin/kvmd-oled ; argv[]=/usr/bin/kvmd-oled --clear-on-exit ; "
    "ignore_errors=no ; start_time=[n/a] ; stop_time=[n/a] ; pid=0 ; code=(null) ; status=0/0 }\n"
)


class DimTestCase(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDevice()
        self.dev.command = lambda *args: self.dev.calls.append(("command",) + args)
        for target, attr, value in [
            (oled_ctl, "_device", self.dev),
            (oled_manager.os, "system", mock.DEFAULT),
            (oled_manager.time, "sleep", mock.DEFAULT),
        ]:
            p = mock.patch.object(target, attr, value)
            p.start()
            self.addCleanup(p.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = mock.patch.object(oled_manager, "DROPIN", Path(tmp.name) / "d" / "zz-night.conf")
        p.start()
        self.addCleanup(p.stop)


class ExecStartTest(unittest.TestCase):
    def test_argv_from_systemctl_show(self):
        self.assertEqual(oled_manager.exec_start_argv(SHOW), "/usr/bin/kvmd-oled --clear-on-exit")

    def test_no_argv(self):
        self.assertIsNone(oled_manager.exec_start_argv(""))


class DropInTest(DimTestCase):
    def test_install_keeps_current_exec_start_and_adds_contrast(self):
        with mock.patch.object(oled_manager, "systemctl_show_exec_start", return_value=SHOW):
            oled_manager.install_night_dropin(0)
        text = oled_manager.DROPIN.read_text()
        self.assertIn("ExecStart=\n", text)
        self.assertIn("ExecStart=/usr/bin/kvmd-oled --clear-on-exit --contrast 0 --low-contrast 0\n", text)

    def test_install_without_exec_start_writes_nothing(self):
        with mock.patch.object(oled_manager, "systemctl_show_exec_start", return_value=""):
            oled_manager.install_night_dropin(0)
        self.assertFalse(oled_manager.DROPIN.exists())

    def test_remove(self):
        oled_manager.DROPIN.parent.mkdir(parents=True)
        oled_manager.DROPIN.write_text("x")
        oled_manager.remove_night_dropin()
        self.assertFalse(oled_manager.DROPIN.exists())
        oled_manager.remove_night_dropin()  # already gone: no error


class ApplyDimTest(DimTestCase):
    def test_writes_precharge_vcomh_and_contrast(self):
        oled_manager.apply_dim()
        self.assertEqual(self.dev.calls, [
            ("command", 0xD9, 0x22),
            ("command", 0xDB, 0x20),
            ("contrast", oled_manager.CONTRAST_NIGHT),
        ])


class DimPhaseTest(DimTestCase):
    def test_dim_is_rewritten_during_the_first_seconds_of_a_phase(self):
        with mock.patch.object(oled_manager, "apply_dim") as apply_dim:
            oled_manager.dim_phase_start()
        self.assertEqual(apply_dim.call_count, int(oled_manager.DIM_WINDOW / oled_manager.DIM_STEP))

    def test_contrast_is_clamped(self):
        with mock.patch.object(oled_manager, "CONTRAST_NIGHT", 300):
            oled_manager.apply_dim()
        self.assertEqual(self.dev.calls[-1], ("contrast", 255))


class StaleDropInTest(DimTestCase):
    def test_stale_dropin_at_start_up_also_stops_the_info_screen(self):
        oled_manager.DROPIN.parent.mkdir(parents=True)
        oled_manager.DROPIN.write_text("x")
        with mock.patch.object(oled_manager, "stop_info") as stop_info:
            oled_manager.clean_stale_dropin()
        stop_info.assert_called_once()
        self.assertFalse(oled_manager.DROPIN.exists())

    def test_no_stale_dropin_leaves_the_info_screen_alone(self):
        with mock.patch.object(oled_manager, "stop_info") as stop_info:
            oled_manager.clean_stale_dropin()
        stop_info.assert_not_called()


class DimCycleTest(DimTestCase):
    def test_dim_cycle_dims_info_and_animation(self):
        with mock.patch.object(oled_manager, "ANIM_DIR", Path(__file__).parent.parent / "animations"), \
             mock.patch.object(oled_manager.subprocess, "Popen", return_value=FakeProcess()), \
             mock.patch.object(oled_manager, "dim_phase_start") as dim_phase_start, \
             mock.patch.object(oled_manager, "set_contrast") as set_contrast:
            oled_manager.run_cycle(dim=True)
        self.assertEqual(dim_phase_start.call_count, 2)
        set_contrast.assert_not_called()

    def test_day_cycle_does_not_dim(self):
        with mock.patch.object(oled_manager, "ANIM_DIR", Path(__file__).parent.parent / "animations"), \
             mock.patch.object(oled_manager.subprocess, "Popen", return_value=FakeProcess()), \
             mock.patch.object(oled_manager, "dim_phase_start") as dim_phase_start, \
             mock.patch.object(oled_manager, "set_contrast"):
            oled_manager.run_cycle()
        dim_phase_start.assert_not_called()


class DimMainLoopTest(DimTestCase):
    def test_dim_night_keeps_cycling_and_cleans_up_in_the_morning(self):
        nights = iter([True, True, False])
        events = []

        def fake_is_night(*_):
            try:
                return next(nights)
            except StopIteration:
                raise KeyboardInterrupt

        with mock.patch.object(oled_manager, "NIGHT_MODE", "dim"), \
             mock.patch.object(oled_manager, "is_night", fake_is_night), \
             mock.patch.object(oled_manager, "signal"), \
             mock.patch.object(oled_manager, "check_config", return_value=[]), \
             mock.patch.object(oled_manager, "enter_night", lambda: events.append("off")), \
             mock.patch.object(oled_manager, "install_night_dropin", lambda c: events.append("dropin")), \
             mock.patch.object(oled_manager, "remove_night_dropin", lambda: events.append("undrop")), \
             mock.patch.object(oled_manager, "clean_stale_dropin", lambda: events.append("clean")), \
             mock.patch.object(oled_manager, "stop_info", lambda: events.append("stop_info")), \
             mock.patch.object(oled_manager, "run_cycle", lambda dim=False: events.append(f"cycle dim={dim}")):
            with self.assertRaises(KeyboardInterrupt):
                oled_manager.main()
        self.assertEqual(events, [
            "clean",  # stale drop-in from a crash is removed at start-up
            "stop_info", "dropin", "cycle dim=True", "cycle dim=True",
            "undrop", "cycle dim=False",
        ])


class NightModeConfigTest(unittest.TestCase):
    def test_invalid_night_mode_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.conf"
            path.write_text("night_mode = dark\n")
            warnings = oled_manager.check_config(path)
        self.assertEqual(len(warnings), 1)
        self.assertIn("night_mode", warnings[0])


if __name__ == "__main__":
    unittest.main()
