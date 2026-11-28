import unittest
from unittest import mock

import oled_ctl
import oled_manager


class FakeDevice:
    def __init__(self):
        self.calls = []

    def clear(self):
        self.calls.append("clear")

    def hide(self):
        self.calls.append("hide")

    def show(self):
        self.calls.append("show")

    def contrast(self, level):
        self.calls.append(("contrast", level))


class FakeProcess:
    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


class OledTestCase(unittest.TestCase):
    def setUp(self):
        self.dev = FakeDevice()
        patcher = mock.patch.object(oled_ctl, "_device", self.dev)
        patcher.start()
        self.addCleanup(patcher.stop)
        sys_patch = mock.patch.object(oled_manager.os, "system")
        sys_patch.start()
        self.addCleanup(sys_patch.stop)


class IsNightTest(unittest.TestCase):
    def test_window_across_midnight(self):
        night = oled_manager.is_night
        self.assertTrue(night("23:00", "23:00", "07:00"))
        self.assertTrue(night("02:30", "23:00", "07:00"))
        self.assertFalse(night("07:00", "23:00", "07:00"))
        self.assertFalse(night("12:00", "23:00", "07:00"))

    def test_window_within_one_day(self):
        night = oled_manager.is_night
        self.assertTrue(night("01:00", "01:00", "06:00"))
        self.assertTrue(night("03:00", "01:00", "06:00"))
        self.assertFalse(night("06:00", "01:00", "06:00"))
        self.assertFalse(night("12:00", "01:00", "06:00"))
        self.assertFalse(night("00:30", "01:00", "06:00"))

    def test_hours_without_leading_zero(self):
        night = oled_manager.is_night
        self.assertTrue(night("02:30", "23:00", "7:00"))
        self.assertFalse(night("12:00", "23:00", "7:00"))
        self.assertTrue(night("03:00", "1:00", "6:00"))

    def test_same_time_means_no_night(self):
        self.assertFalse(oled_manager.is_night("23:00", "23:00", "23:00"))
        self.assertFalse(oled_manager.is_night("03:00", "23:00", "23:00"))


class StopScreensaverTest(OledTestCase):
    def test_clears_the_last_frame(self):
        oled_manager.current_screensaver = FakeProcess()
        oled_manager.stop_screensaver()
        self.assertIsNone(oled_manager.current_screensaver)
        self.assertIn("clear", self.dev.calls)


class SetContrastTest(OledTestCase):
    def test_out_of_range_is_clamped(self):
        oled_ctl.set_contrast(300)
        oled_ctl.set_contrast(-5)
        self.assertEqual(self.dev.calls, [("contrast", 255), ("contrast", 0)])


class NightTransitionTest(OledTestCase):
    def test_enter_night_clears_and_switches_off(self):
        oled_manager.enter_night()
        self.assertEqual(self.dev.calls[-2:], ["clear", "hide"])

    def test_leave_night_switches_on(self):
        oled_manager.leave_night()
        self.assertEqual(self.dev.calls[-1], "show")


class MainLoopTest(OledTestCase):
    def test_switches_off_once_per_night_and_on_in_the_morning(self):
        nights = iter([True, True, True, False])
        events = []

        def fake_is_night(*_):
            try:
                return next(nights)
            except StopIteration:
                raise KeyboardInterrupt  # ends main()

        with mock.patch.object(oled_manager, "is_night", fake_is_night), \
             mock.patch.object(oled_manager, "signal"), \
             mock.patch.object(oled_manager, "check_config", return_value=[]), \
             mock.patch.object(oled_manager, "clean_stale_dropin"), \
             mock.patch.object(oled_manager, "NIGHT_MODE", "off"), \
             mock.patch.object(oled_manager.time, "sleep"), \
             mock.patch.object(oled_manager, "enter_night", lambda: events.append("enter")), \
             mock.patch.object(oled_manager, "leave_night", lambda: events.append("leave")), \
             mock.patch.object(oled_manager, "run_cycle", lambda: events.append("cycle")):
            with self.assertRaises(KeyboardInterrupt):
                oled_manager.main()
        self.assertEqual(events, ["enter", "leave", "cycle"])


if __name__ == "__main__":
    unittest.main()
