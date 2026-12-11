#!/usr/bin/env python3
"""The touchpad on or off, the way GNOME's Settings → Mouse & Touchpad
switches it.

GNOME keeps the switch in `org.gnome.desktop.peripherals.touchpad
send-events`: `enabled`, `disabled`, or `disabled-on-external-mouse`, and
Mutter applies it to every touchpad, the detachable keyboard's included (read
from gsettings-desktop-schemas' org.gnome.desktop.peripherals.gschema.xml;
VERIFY-ON-HW that Mutter honours it for the keyboard on Bluetooth as well as
docked). Writing the same key as Settings means the Settings switch and this
one never disagree.

`disabled-on-external-mouse` counts as on: the touchpad works until a mouse
is plugged in, so a toggle from there turns it off.

Usage:
  touchpad.py [show]      print on or off
  touchpad.py on|off      set it, with a popup
  touchpad.py toggle      the other one (what F11 runs with F11_TOUCHPAD=1)
Exit: 0 done · 1 gsettings failed · 64 usage.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shell_ext  # noqa: E402  (same directory; the popup)

SCHEMA = "org.gnome.desktop.peripherals.touchpad"
KEY = "send-events"
ICON = "input-touchpad-symbolic"


def run(argv):
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return proc.returncode, proc.stdout if proc.returncode == 0 else proc.stderr


class TouchpadError(Exception):
    pass


class GSettings:
    def __init__(self, runner=run):
        self.runner = runner

    def get(self):
        rc, out = self.runner(["gsettings", "get", SCHEMA, KEY])
        if rc != 0:
            raise TouchpadError(f"gsettings get {SCHEMA} {KEY} failed: {out.strip()}")
        return out.strip().strip("'")

    def set(self, value):
        rc, out = self.runner(["gsettings", "set", SCHEMA, KEY, value])
        if rc != 0:
            raise TouchpadError(f"gsettings set {SCHEMA} {KEY} failed: {out.strip()}")


def current(store):
    return "off" if store.get() == "disabled" else "on"


def main(argv, store=None, popup=shell_ext.osd):
    verb = argv[0] if argv else "show"
    if verb not in ("show", "on", "off", "toggle") or len(argv) > 1:
        print(__doc__.split("Usage:")[1].rstrip(), file=sys.stderr)
        return 64
    store = store or GSettings()
    try:
        state = current(store)
        if verb == "show":
            print(state)
            return 0
        if verb == "toggle":
            verb = "on" if state == "off" else "off"
        store.set("enabled" if verb == "on" else "disabled")
    except TouchpadError as e:
        print(f"touchpad: {e}", file=sys.stderr)
        return 1
    # With the touchpad off there is no pointer feedback that the key
    # worked, so say it, as MyASUS does for its own Fn keys.
    popup(ICON, "Touchpad on" if verb == "on" else "Touchpad off")
    print(verb)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
