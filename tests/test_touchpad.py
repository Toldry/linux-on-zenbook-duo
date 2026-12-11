"""touchpad: which value a toggle writes, and the popup it shows. The store
is a fake; nothing here runs gsettings."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import touchpad  # noqa: E402


class FakeStore:
    def __init__(self, value):
        self.value = value
        self.writes = []

    def get(self):
        return self.value

    def set(self, value):
        self.writes.append(value)
        self.value = value


class FailingStore(FakeStore):
    def set(self, value):
        raise touchpad.TouchpadError("no session bus")


def quiet(argv, store, popups):
    devnull = open(os.devnull, "w")
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = devnull
    try:
        return touchpad.main(argv, store, popup=lambda icon, label: popups.append(label))
    finally:
        sys.stdout, sys.stderr = old_out, old_err
        devnull.close()


class TouchpadTest(unittest.TestCase):
    def test_toggle_from_on_turns_it_off_with_a_popup(self):
        store, popups = FakeStore("enabled"), []
        self.assertEqual(quiet(["toggle"], store, popups), 0)
        self.assertEqual(store.writes, ["disabled"])
        self.assertEqual(popups, ["Touchpad off"])

    def test_toggle_from_off_turns_it_on(self):
        store, popups = FakeStore("disabled"), []
        self.assertEqual(quiet(["toggle"], store, popups), 0)
        self.assertEqual(store.writes, ["enabled"])
        self.assertEqual(popups, ["Touchpad on"])

    def test_off_only_with_a_mouse_counts_as_on(self):
        store, popups = FakeStore("disabled-on-external-mouse"), []
        self.assertEqual(quiet(["toggle"], store, popups), 0)
        self.assertEqual(store.writes, ["disabled"])

    def test_show_writes_nothing_and_shows_no_popup(self):
        store, popups = FakeStore("enabled"), []
        self.assertEqual(quiet(["show"], store, popups), 0)
        self.assertEqual((store.writes, popups), ([], []))

    def test_a_failed_write_is_exit_1_and_no_popup(self):
        store, popups = FailingStore("enabled"), []
        self.assertEqual(quiet(["toggle"], store, popups), 1)
        self.assertEqual(popups, [])

    def test_usage(self):
        self.assertEqual(quiet(["sideways"], FakeStore("enabled"), []), 64)


if __name__ == "__main__":
    unittest.main()
