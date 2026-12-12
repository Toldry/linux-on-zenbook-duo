"""watch_displays: what can be checked without a session bus.

The module needs PyGObject to import at all, so every test here is skipped on
an interpreter without it; CI runs the suite once with and once without."""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))

try:
    import watch_displays  # noqa: E402
except SystemExit:  # the module exits 1 when gi is missing
    watch_displays = None


class FakeProxy:
    def __init__(self):
        self.connected = []

    def connect(self, signal, handler):
        self.connected.append((signal, handler))


@unittest.skipIf(watch_displays is None, "PyGObject not importable here")
class ProxyResubscribeTest(unittest.TestCase):
    def test_a_fresh_proxy_gets_the_monitors_changed_handler(self):
        # converge() drops the proxy after a D-Bus failure; the subscription
        # lives on the proxy object and has to be made again on the new one
        # or the daemon only wakes for the keyboard poll from then on.
        w = watch_displays.Watcher()
        with mock.patch.object(watch_displays.displayctl, "proxy", side_effect=lambda: FakeProxy()):
            w._subscribe = True
            first = w.proxy()
            self.assertEqual([s for s, _h in first.connected], ["g-signal"])
            self.assertIs(w.proxy(), first, "the proxy is cached while it works")
            w._proxy = None  # what converge() does on a DisplayCtlError
            second = w.proxy()
            self.assertIsNot(second, first)
            self.assertEqual([s for s, _h in second.connected], ["g-signal"])

    def test_a_stale_helper_is_tried_once_until_it_changes(self):
        # The installed helper predates login-layout (exit 64). One push, one
        # line; then nothing until the file's mtime changes (a reinstall).
        import tempfile

        class FakeProc:
            returncode = 64

            def poll(self):
                return 64
        calls = []
        w = watch_displays.Watcher()
        with tempfile.TemporaryDirectory() as d:
            helper = os.path.join(d, "zenduo-helper")
            with open(helper, "w") as f:
                f.write("#!/bin/sh\n")
            os.utime(helper, (1000, 1000))
            with mock.patch.object(watch_displays, "HELPER", helper), \
                 mock.patch.object(watch_displays.monitors_xml, "gdm_monitors_path", lambda: "/x"), \
                 mock.patch.object(watch_displays.subprocess, "Popen",
                                   lambda *a, **k: (calls.append(a), FakeProc())[1]), \
                 mock.patch.dict(os.environ, {"ZENDUO_LOGIN_SCREEN_LAYOUT": "1"}):
                w.push_login_screen()
                w.reap_children()
                w.push_login_screen()
                w.push_login_screen()
                self.assertEqual(len(calls), 1, "no retry while the helper is unchanged")
                os.utime(helper, (2000, 2000))
                w.push_login_screen()
                self.assertEqual(len(calls), 2, "a reinstalled helper is tried again")

    def test_the_bottom_panel_coming_on_gets_its_slider_checked(self):
        # Mutter can tie eDP-2's slider to the top panel's backlight while
        # the panel is switching on, whoever switched it on (user report,
        # 2026-11-16, external monitor). Off -> on matches the level too;
        # already on at the daemon's start only checks; staying on is quiet.
        w = watch_displays.Watcher()
        verbs = []
        with mock.patch.object(w, "sync_bottom_backlight",
                               lambda match=True: verbs.append(match)):
            w.note_bottom_panel(True)    # lit when the daemon started
            w.note_bottom_panel(True)    # still lit
            w.note_bottom_panel(False)   # docked
            w.note_bottom_panel(False)
            w.note_bottom_panel(True)    # undocked, or a monitor plugged in
        self.assertEqual(verbs, [False, True])

    def test_a_monitor_change_or_resume_rechecks_a_panel_that_stayed_lit(self):
        # Mutter binds the backlights again on every monitor change and on
        # resume, so a panel lit throughout can lose its slider too; the
        # check's own re-apply must not start another one straight away.
        w = watch_displays.Watcher()
        verbs = []
        clock = [100.0]
        with mock.patch.object(w, "sync_bottom_backlight",
                               lambda match=True: verbs.append(match)), \
             mock.patch.object(watch_displays.time, "monotonic", lambda: clock[0]):
            w.note_bottom_panel(True)                     # login: check
            w.note_bottom_panel(True)                     # a poll: nothing
            w.on_monitors_changed(None, None, "MonitorsChanged", None)
            w.note_bottom_panel(True)                     # the check's own re-apply: quiet
            clock[0] += watch_displays.BACKLIGHT_RECHECK_SECONDS
            w.on_monitors_changed(None, None, "MonitorsChanged", None)
            w.note_bottom_panel(True)                     # recheck
            clock[0] += 1
            w.on_monitors_changed(None, None, "MonitorsChanged", None)
            w.note_bottom_panel(True)                     # the check's re-apply: quiet
            clock[0] += watch_displays.BACKLIGHT_RECHECK_SECONDS
            w._recheck_backlight = True                   # as a resume sets it
            w.note_bottom_panel(True)                     # recheck
            w.on_monitors_changed(None, None, "MonitorsChanged", None)
            w.note_bottom_panel(False)                    # docked: nothing
            w.note_bottom_panel(True)                     # undocked: match
        self.assertEqual(verbs, [False, False, False, True])

    def test_check_has_no_sysfs_fallback_and_match_keeps_it(self):
        scripts = []

        class FakeProc:
            def poll(self):
                return 0
        w = watch_displays.Watcher()
        with mock.patch.object(watch_displays.subprocess, "Popen",
                               lambda argv, **k: (scripts.append(argv[2]), FakeProc())[1]):
            w.sync_bottom_backlight(match=False)
            w.sync_bottom_backlight(match=True)
        self.assertIn("brightness check", scripts[0])
        self.assertNotIn("sync-backlight", scripts[0])
        self.assertIn("brightness match", scripts[1])
        self.assertIn("sync-backlight", scripts[1])
        # Settle first, then several tries before the sysfs copy, which GNOME
        # Shell never hears of (a user's journal, 2026-12-12).
        self.assertTrue(scripts[1].startswith(f"sleep {watch_displays.MATCH_DELAY_SECONDS};"))
        self.assertEqual(scripts[1].count("brightness match"),
                         1 + watch_displays.MATCH_RETRIES)

    def test_touch_is_pinned_once_per_start_and_never_by_once(self):
        # GNOME's own guess puts both touchscreens on the top panel; the daemon
        # writes the mapping on the first state Mutter answers with, and
        # `duo apply-displays` (--once) never does, since it is the dock policy.
        w = watch_displays.Watcher()
        calls, lines = [], []
        with mock.patch.object(watch_displays.touch_map, "pin",
                               side_effect=lambda mons: (calls.append(mons), ["ELAN9009:00 touch -> eDP-2"])[1]), \
             mock.patch.object(watch_displays, "log", side_effect=lines.append):
            w.maybe_pin_touch({"eDP-1": {}})
            self.assertEqual(calls, [], "a Watcher that run() did not start pins nothing")
            w._touch_pending = True
            w.maybe_pin_touch({"eDP-1": {}})
            w.maybe_pin_touch({"eDP-1": {}})
        self.assertEqual(len(calls), 1)
        self.assertEqual(lines, ["touch mapping: ELAN9009:00 touch -> eDP-2"])

    def test_a_failed_write_is_one_line_not_a_crash(self):
        w = watch_displays.Watcher()
        w._touch_pending = True
        lines = []
        err = watch_displays.touch_map.MapError("gsettings set failed: no session")
        with mock.patch.object(watch_displays.touch_map, "pin", side_effect=err), \
             mock.patch.object(watch_displays, "log", side_effect=lines.append):
            w.maybe_pin_touch({})
        self.assertEqual(lines, ["touch mapping not written: gsettings set failed: no session"])

    def test_the_knob(self):
        with mock.patch.dict(os.environ, {"ZENDUO_TOUCH_MAPPING": "0"}):
            self.assertFalse(watch_displays.touch_mapping_on())
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ZENDUO_TOUCH_MAPPING", None)
            self.assertTrue(watch_displays.touch_mapping_on())

    def test_a_failed_restore_is_retried_and_not_recorded_over(self):
        # The apply that puts a remembered layout back can fail (Mutter busy
        # mid-hotplug). What is on screen is then Mutter's fallback, and the
        # settle timer used to record exactly that over the remembered entry.
        import monitors_xml
        w = watch_displays.Watcher()
        w.docked = False
        w._topology = ("x",)
        stored = monitors_xml.Configuration([], [], "logical")
        err = watch_displays.displayctl.DisplayCtlError("ApplyMonitorsConfig failed", 1)
        with mock.patch.object(watch_displays.monitors_xml, "stored_for", return_value=stored), \
             mock.patch.object(watch_displays.displayctl, "build_from_stored", return_value=[]), \
             mock.patch.object(watch_displays.displayctl, "logicals_shape", return_value="a"), \
             mock.patch.object(watch_displays.monitors_xml, "snapshot") as snap, \
             mock.patch.object(watch_displays.displayctl, "apply_config", side_effect=err), \
             mock.patch.object(w, "proxy", return_value=None), \
             mock.patch.object(w, "schedule"), \
             mock.patch.object(watch_displays, "log"):
            snap.return_value.shape.return_value = "b"
            w._restore_pending = False
            self.assertFalse(w.restore_remembered(1, {}, [], {}))
        self.assertTrue(w._restore_pending, "the restore is still owed")
        with mock.patch.object(watch_displays.monitors_xml, "remember") as remember, \
             mock.patch.dict(os.environ, {"ZENDUO_REMEMBER_LAYOUT": "1"}):
            w.record_layout()
        remember.assert_not_called()

    def test_no_subscription_outside_the_daemon(self):
        # --once has no main loop; a handler on its proxy would never fire.
        w = watch_displays.Watcher()
        with mock.patch.object(watch_displays.displayctl, "proxy", side_effect=lambda: FakeProxy()):
            self.assertEqual(w.proxy().connected, [])


if __name__ == "__main__":
    unittest.main()
