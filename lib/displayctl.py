#!/usr/bin/env python3
"""Mutter DisplayConfig client for the ASUS Zenbook Duo (zenduo).

Talks to org.gnome.Mutter.DisplayConfig over the session D-Bus — the same
API GNOME Settings uses — instead of the unpackaged gnome-monitor-config
tool or xrandr (useless on Wayland).

Commands:
    state [--json]     print connectors, modes, and the current layout
    top                enable the top panel (eDP-1) only
    bottom             enable the bottom panel (eDP-2) only
    both               enable both panels, bottom stacked below top
    toggle             bottom panel on <-> off
    only C1 [C2 ...]   enable exactly these connectors
    layout <verb>      the remembered per-monitor-set layout (Windows' Win+P):
                       show | laptop | external | extend | mirror | cycle |
                       remember | forget
    brightness up|down step both panels' backlight one GNOME slider step
    brightness match   set the bottom panel to the top panel's level
                       through Mutter (GNOME 49+, where gsd-power no longer does it)
    brightness check   make sure each panel's slider reaches that panel's own
                       backlight, and make Mutter look again if it does not

Safety invariant (docs/DESIGN.md, R10): any configuration that would leave ZERO
enabled panels is refused with exit code 2.

Applies with Mutter's "temporary" method by default, so a broken layout
never persists across a session restart; set ZENDUO_APPLY_METHOD=persistent
to write monitors.xml instead.

Every layout-changing command records a manual override (see dock.py) so the
watch-displays daemon stops enforcing the dock policy until the keyboard is
docked or undocked. Set ZENDUO_MANAGED=1 to suppress that — the daemon does,
for its own applies.

Also importable: watch_displays drives the helpers below in-process, so
failures raise DisplayCtlError (carrying the exit code) instead of exiting.

Exit codes: 0 ok · 1 D-Bus/environment failure · 2 refused by invariant ·
64 usage error.
"""

import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dock  # noqa: E402  (same directory; shares dock state + override marker)
import monitors_xml  # noqa: E402  (same directory; Mutter's layout memory)

class DisplayCtlError(Exception):
    """A failure that carries the exit code the CLI should report.

    The daemon catches these and retries; running as a script, main() turns
    them back into the documented exit codes.
    """

    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


GI_MISSING = ("displayctl: python3-gi (PyGObject) is missing for this interpreter "
              "(run: sudo ./install.sh --system, or set DUO_PYGI to a python that has it)")

# gi is imported lazily so the pure layout functions (build_config and friends)
# stay importable — and unit-testable — on a machine without PyGObject. Anything
# that actually talks to Mutter calls _require_gi() first.
try:
    from gi.repository import Gio, GLib  # python3-gi, installed by system/10-packages.sh
    HAVE_GI = True
except ImportError:
    Gio = GLib = None
    HAVE_GI = False


def _require_gi():
    if not HAVE_GI:
        raise DisplayCtlError(GI_MISSING, 1)

TOP = "eDP-1"
BOTTOM = "eDP-2"

BUS_NAME = "org.gnome.Mutter.DisplayConfig"
OBJ_PATH = "/org/gnome/Mutter/DisplayConfig"

METHOD_VERIFY = 0
METHOD_TEMPORARY = 1
METHOD_PERSISTENT = 2


def proxy():
    _require_gi()
    try:
        return Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None,
            BUS_NAME, OBJ_PATH, BUS_NAME, None)
    except GLib.Error as e:
        raise DisplayCtlError(f"cannot reach Mutter on the session bus: {e.message}", 1)


def get_state(p):
    """Return (serial, monitors, logical_monitors, properties).

    GetCurrentState signature:
      monitors:         a((ssss)a(siiddada{sv})a{sv})
      logical_monitors: a(iiduba(ssss)a{sv})
    """
    try:
        return p.call_sync("GetCurrentState", None, Gio.DBusCallFlags.NONE, -1, None).unpack()
    except GLib.Error as e:
        raise DisplayCtlError(f"GetCurrentState failed: {e.message}", 1)


def parse_monitors(monitors):
    """Flatten Mutter's monitor structs into dicts keyed by connector."""
    out = {}
    for (spec, modes, props) in monitors:
        connector, vendor, product, serial = spec
        parsed_modes = []
        for (mode_id, width, height, refresh, pref_scale, scales, mprops) in modes:
            parsed_modes.append({
                "id": mode_id, "width": width, "height": height,
                "refresh": refresh, "preferred_scale": pref_scale,
                "is_current": bool(mprops.get("is-current", False)),
                "is_preferred": bool(mprops.get("is-preferred", False)),
                # Carried so a remembered layout round-trips exactly; mutter
                # writes both into monitors.xml when they are set.
                "interlace": bool(mprops.get("is-interlaced", False)),
                "variable": mprops.get("refresh-rate-mode") == "variable",
            })
        out[connector] = {
            "connector": connector, "vendor": vendor,
            "product": product, "serial": serial,
            "modes": parsed_modes,
            "builtin": bool(props.get("is-builtin", False)),
            "underscanning": bool(props.get("is-underscanning", False)),
        }
    return out


def enabled_connectors(logical_monitors):
    found = []
    for (_x, _y, _scale, _transform, _primary, assigned, _props) in logical_monitors:
        for (connector, _v, _p, _s) in assigned:
            found.append(connector)
    return found


def current_layout(logical_monitors):
    """connector -> {x, y, scale, transform, primary} for enabled monitors."""
    layout = {}
    for (x, y, scale, transform, primary, assigned, _props) in logical_monitors:
        for (connector, _v, _p, _s) in assigned:
            layout[connector] = {"x": x, "y": y, "scale": scale,
                                 "transform": transform, "primary": primary}
    return layout


def pick_mode(mon, prefer=None):
    """The mode to use: a remembered one if the monitor still has it.

    `prefer` is a monitors_xml.Mode. Matching is mutter's own test (exact
    width and height, refresh within 0.001 Hz); a monitor whose mode list
    shifted keeps the same resolution at its best rate rather than silently
    reverting to the preferred mode.
    """
    if prefer is not None:
        for m in mon["modes"]:
            if prefer.matches(m["width"], m["height"], m["refresh"]):
                return m
        same_size = [m for m in mon["modes"]
                     if (m["width"], m["height"]) == (prefer.width, prefer.height)]
        if same_size:
            return max(same_size, key=lambda m: m["refresh"])
    for m in mon["modes"]:
        if m["is_current"]:
            return m
    for m in mon["modes"]:
        if m["is_preferred"]:
            return m
    return mon["modes"][0]


def mode_resolver(monitors):
    """(connector, remembered mode) -> a mode id this monitor really has.

    monitors_xml never rebuilds a mode id itself: the string is the backend's
    ("1920x1080@74.973" here), so it is always looked up in live state.
    """
    def resolve(connector, mode):
        return pick_mode(monitors[connector], mode)["id"]
    return resolve


def logical_size(mode, scale, layout_mode, transform=0):
    """Size a logical monitor occupies, honoring Mutter's layout mode
    (1 = logical/scaled coordinates, 2 = physical pixels).

    Odd transforms (1/3/5/7 = 90°/270° and their flipped variants) rotate the
    panel, so Mutter derives the logical size with width and height swapped —
    ignoring that produced overlapping layouts that ApplyMonitorsConfig rejects.
    """
    w, h = mode["width"], mode["height"]
    if transform % 2:
        w, h = h, w
    if layout_mode == 2:
        return w, h
    return round(w / scale), round(h / scale)


def overlaps(a, b):
    """True if two (x, y, w, h) rectangles intersect."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def touches(a, b):
    """True if two rectangles share a border of non-zero length, or overlap."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    if overlaps(a, b):
        return True
    if (ax + aw == bx or bx + bw == ax) and min(ay + ah, by + bh) > max(ay, by):
        return True
    if (ay + ah == by or by + bh == ay) and min(ax + aw, bx + bw) > max(ax, bx):
        return True
    return False


def contiguous(rects):
    """True if every rectangle is reachable from the first by shared borders.

    Mutter rejects a layout whose logical monitors are not all adjacent
    ("Logical monitors not adjacent"), which is easy to produce by accident:
    keep an external monitor at the coordinates it had while two panels were
    stacked above it, then disable one of those panels, and the gap left
    behind strands it.
    """
    if len(rects) < 2:
        return True
    seen = {0}
    queue = [0]
    while queue:
        i = queue.pop()
        for j in range(len(rects)):
            if j not in seen and touches(rects[i], rects[j]):
                seen.add(j)
                queue.append(j)
    return len(seen) == len(rects)


def order_connectors(want, internal=(TOP, BOTTOM)):
    """Internal panels first, top above bottom, externals after.

    build_config stacks internal panels in the order it is handed them, and
    Mutter reports enabled connectors in no particular order, so any list
    assembled from live state has to be put back into physical order first.
    """
    return ([c for c in internal if c in want]
            + [c for c in want if c not in internal])


def build_config(monitors, logical_monitors, properties, want,
                 internal=(TOP, BOTTOM), prefer_modes=None):
    """Build the ApplyMonitorsConfig logical-monitor list enabling exactly
    the connectors in `want`.

    Every monitor keeps the position the reference gives it, panels and
    externals alike, so a remembered arrangement (an external to the left of
    or above the laptop, the panels side by side) is replayed as it was and a
    desk arrangement survives every dock/undock. A panel with no position in
    the reference goes directly under the top panel (or above the bottom
    one); an external with none, or whose old spot now collides with the
    panels, is appended below everything.

    Two rules Mutter enforces on the result, both of which it rejects outright:
    the layout must start at the origin, and every monitor must be adjacent to
    another. Preserved external coordinates can violate the second one whenever
    the internal stack shrinks, so a layout that comes out disconnected is
    rebuilt as a plain vertical stack rather than handed over to be refused.
    """
    if not want:
        raise DisplayCtlError("REFUSED — zero enabled panels is never allowed (R10)", 2)
    missing = [c for c in want if c not in monitors]
    if missing:
        raise DisplayCtlError(f"unknown connector(s): {', '.join(missing)} "
                              f"(have: {', '.join(monitors)})", 64)

    layout_mode = int(properties.get("layout-mode", 1))
    layout = current_layout(logical_monitors)
    # A remembered layout is replayed by passing its own logical monitors in
    # as `logical_monitors` (same shape as GetCurrentState) plus its modes
    # here, so positions, scales, rotation, primary and modes all come from
    # what the user last had rather than from what is on screen now.
    prefer_modes = prefer_modes or {}

    # Keep the user's primary monitor primary as long as it stays enabled;
    # only fall back to the first panel when the old primary is being disabled.
    prev_primary = next((c for c in want
                         if layout.get(c) and layout[c]["primary"]), None)
    primary_connector = prev_primary or want[0]

    def geometry(connector):
        mode = pick_mode(monitors[connector], prefer_modes.get(connector))
        prev = layout.get(connector)
        scale = prev["scale"] if prev else mode["preferred_scale"]
        transform = prev["transform"] if prev else 0
        w, h = logical_size(mode, scale, layout_mode, transform)
        return mode, prev, scale, transform, w, h

    # Every monitor goes back where the reference had it. Only a monitor with
    # no position there (a panel being switched on), or whose old spot now
    # collides, is placed by rule. Stacking the panels at x=0 unconditionally
    # is what made a remembered layout with a monitor to the LEFT of or ABOVE
    # the laptop come back with that monitor moved underneath it: Mutter
    # restored the user's layout on hotplug and watch-displays, "restoring"
    # the same entry, applied the restacked version over it a moment later.
    rects = {}       # connector -> (x, y, w, h)
    chosen = {}      # connector -> (mode, scale, transform)
    panels = [c for c in want if c in internal]
    externals = [c for c in want if c not in internal]

    def collides(rect, against):
        return any(overlaps(rect, rects[c]) for c in against)

    # Panels first: they are bolted together, so they outrank externals.
    unplaced = []
    for connector in panels:
        mode, prev, scale, transform, w, h = geometry(connector)
        chosen[connector] = (mode, scale, transform)
        rect = (prev["x"], prev["y"], w, h) if prev else None
        if rect is None or collides(rect, rects):
            unplaced.append((connector, w, h))
        else:
            rects[connector] = rect
    for connector, w, h in unplaced:
        # Physically the bottom panel is under the top one, so a panel with no
        # usable position goes against the other panel: below the panel that
        # precedes it in `internal`, or above the one that follows it.
        rank = internal.index(connector)
        above = next((c for c in reversed(internal[:rank]) if c in rects), None)
        below = next((c for c in internal[rank + 1:] if c in rects), None)
        if above is not None:
            ax, ay, _aw, ah = rects[above]
            rect = (ax, ay + ah, w, h)
        elif below is not None:
            bx, by, _bw, _bh = rects[below]
            rect = (bx, by - h, w, h)
        else:
            rect = (0, 0, w, h)
        if collides(rect, rects):
            rect = (0, max(r[1] + r[3] for r in rects.values()), w, h)
        rects[connector] = rect

    for connector in externals:
        mode, prev, scale, transform, w, h = geometry(connector)
        chosen[connector] = (mode, scale, transform)
        rect = (prev["x"], prev["y"], w, h) if prev else None
        if rect is None or collides(rect, rects):
            # No position, or its old spot is now taken: below everything.
            left = min((r[0] for r in rects.values()), default=0)
            bottom = max((r[1] + r[3] for r in rects.values()), default=0)
            rect = (left, bottom, w, h)
        rects[connector] = rect

    order = panels + externals
    placed = [rects[c] for c in order]
    logicals = []
    for connector in order:
        mode, scale, transform = chosen[connector]
        x, y, _w, _h = rects[connector]
        logicals.append((x, y, scale, transform, connector == primary_connector,
                         [(connector, mode["id"], {})]))

    if not contiguous(placed):
        # A preserved position left a hole. Relative placement cannot
        # be salvaged in general, so fall back to the one arrangement that is
        # always valid: everything stacked at x=0, in `want` order.
        logicals = []
        y = 0
        for connector in order:
            mode, scale, transform = chosen[connector]
            logicals.append((0, y, scale, transform, connector == primary_connector,
                             [(connector, mode["id"], {})]))
            y += rects[connector][3]

    # Mutter refuses any layout whose top-left corner is not the origin
    # ("Logical monitors positions are offset"). Externals keep the coordinates
    # they already had, so disabling whatever sat at 0,0 — turning the panels
    # off and leaving an external that lives at x=1920 — would strand the whole
    # layout off-origin. Translate it back as a block, which preserves every
    # monitor's position *relative* to the others.
    min_x = min(lm[0] for lm in logicals)
    min_y = min(lm[1] for lm in logicals)
    if min_x or min_y:
        logicals = [(lx - min_x, ly - min_y, scale, transform, primary, mons)
                    for (lx, ly, scale, transform, primary, mons) in logicals]
    return logicals


def logicals_shape(logicals):
    """What has to match for a layout to count as already applied.

    Position, scale, rotation, primary and the set of connectors driven by
    each logical monitor — not the mode id, which Mutter may satisfy with a
    different but equal mode. Comparable with
    monitors_xml.Configuration.shape().
    """
    return frozenset(
        (x, y, round(scale, 4), transform, primary,
         tuple(sorted(connector for (connector, _mode, _props) in mons)))
        for (x, y, scale, transform, primary, mons) in logicals)


def apply_config(p, serial, logicals, dry_run=False):
    _require_gi()
    method = METHOD_TEMPORARY
    if os.environ.get("ZENDUO_APPLY_METHOD") == "persistent":
        method = METHOD_PERSISTENT
    if dry_run:
        print(f"displayctl: DRY RUN (method={method}):")
        for lm in logicals:
            print(f"  pos=({lm[0]},{lm[1]}) scale={lm[2]} transform={lm[3]} "
                  f"primary={lm[4]} monitors={[m[0] for m in lm[5]]}")
        return
    variant = GLib.Variant(
        "(uua(iiduba(ssa{sv}))a{sv})",
        (serial, method,
         [(x, y, scale, transform, primary,
           [(c, mode_id, props) for (c, mode_id, props) in mons])
          for (x, y, scale, transform, primary, mons) in logicals],
         {}))
    try:
        p.call_sync("ApplyMonitorsConfig", variant, Gio.DBusCallFlags.NONE, -1, None)
    except GLib.Error as e:
        raise DisplayCtlError(f"ApplyMonitorsConfig failed: {e.message}", 1)


# ── the remembered per-monitor-set layout (Windows' Win+P, made to stick) ────

# The order Windows' Win+P steps through, so muscle memory carries over.
LAYOUT_CYCLE = ("laptop", "mirror", "extend", "external")
LAYOUT_VERBS = ("show", "laptop", "external", "extend", "mirror", "cycle",
                "remember", "forget")


def layout_sets(monitors, docked):
    """(internal panels, external monitors) — the two halves of a layout.

    While the keyboard is docked the bottom panel is under it, so it is not
    part of "the laptop's own screens" for as long as that lasts. That keeps
    `duo layout laptop` from lighting a screen nobody can see, exactly as the
    dock policy would immediately do anyway.
    """
    internal = [c for c in (TOP, BOTTOM) if c in monitors]
    if docked:
        internal = [c for c in internal if c != BOTTOM]
    external = [c for c in monitors if c not in (TOP, BOTTOM)]
    return internal, external


def detect_layout(monitors, logical_monitors, enabled, docked):
    """Which of the four layouts is on screen, or None for anything else."""
    if any(len(assigned) > 1 for (*_r, assigned, _p) in logical_monitors):
        return "mirror"
    internal, external = layout_sets(monitors, docked)
    live = set(enabled)
    if external and live == set(external):
        return "external"
    if live == set(internal):
        return "laptop"
    if external and live == set(internal) | set(external):
        return "extend"
    return None


def next_layout(current, has_external):
    """The next layout in the cycle, or None when there is nothing to cycle."""
    if not has_external:
        return None
    if current not in LAYOUT_CYCLE:
        return LAYOUT_CYCLE[0]  # something custom: start the cycle over
    return LAYOUT_CYCLE[(LAYOUT_CYCLE.index(current) + 1) % len(LAYOUT_CYCLE)]


def build_mirror_config(monitors, want):
    """One logical monitor with every wanted monitor cloned onto it.

    Mirroring needs a resolution every monitor has: Mutter drives one logical
    monitor with one mode per output and refuses a clone whose outputs differ
    in size. Scale 1 is the only scale guaranteed to be valid for all of them
    at that mode.
    """
    if len(want) < 2:
        raise DisplayCtlError("REFUSED — mirroring needs at least two monitors "
                              f"(have: {', '.join(want)})", 2)
    shared = None
    for connector in want:
        sizes = {(m["width"], m["height"]) for m in monitors[connector]["modes"]}
        shared = sizes if shared is None else (shared & sizes)
    if not shared:
        detail = "; ".join(
            f"{c} best {max((m['width'], m['height']) for m in monitors[c]['modes'])}"
            for c in want)
        raise DisplayCtlError("REFUSED — these monitors share no resolution, so they "
                              f"cannot show the same picture ({detail})", 2)
    width, height = max(shared, key=lambda s: (s[0] * s[1], s[0]))
    cloned = []
    for connector in want:
        best = max((m for m in monitors[connector]["modes"]
                    if (m["width"], m["height"]) == (width, height)),
                   key=lambda m: m["refresh"])
        cloned.append((connector, best["id"], {}))
    return [(0, 0, 1.0, 0, True, cloned)]


def build_from_stored(config, monitors, properties, drop=()):
    """Logicals that reproduce a remembered layout on today's hardware.

    A mirrored layout is replayed verbatim, since build_config models one
    logical monitor per connector and would un-mirror it. Everything else goes
    through build_config with the remembered layout as its reference, which
    leaves every monitor where it was remembered, and repairs origin and
    adjacency if dropping a panel stranded something.
    """
    want = [c for c in config.enabled_connectors()
            if c in monitors and c not in drop]
    if not want:
        raise DisplayCtlError("the remembered layout enables nothing that is "
                              "connected right now", 2)
    if config.is_mirrored():
        return monitors_xml.to_apply_logicals(
            config, mode_resolver(monitors), drop=drop)
    return build_config(monitors, monitors_xml.as_logical_monitors(config),
                        properties, order_connectors(want),
                        prefer_modes=config.modes())


def as_configuration(monitors, logicals, layout_mode=None):
    """An ApplyMonitorsConfig logical list, as a monitors.xml configuration.

    The mode of each monitor is looked up by its id in live state, so it works
    for a monitor that is not lit right now (and so has no current mode).
    """
    out, enabled = [], set()
    for (x, y, scale, transform, primary, mons) in logicals:
        entries = []
        for (connector, mode_id, _props) in mons:
            mon = monitors[connector]
            m = next(m for m in mon["modes"] if m["id"] == mode_id)
            entries.append(monitors_xml.MonitorEntry(
                monitors_xml.Spec(connector, mon["vendor"], mon["product"],
                                  mon["serial"]),
                monitors_xml.Mode(m["width"], m["height"], m["refresh"],
                                  m.get("interlace", False),
                                  m.get("variable", False)),
                mon.get("underscanning", False)))
            enabled.add(connector)
        out.append(monitors_xml.Logical(x, y, scale, transform, primary,
                                        False, entries))
    disabled = [monitors_xml.Spec(c, mon["vendor"], mon["product"], mon["serial"])
                for c, mon in monitors.items() if c not in enabled]
    return monitors_xml.Configuration(out, disabled, layout_mode)


def remembered_reference(logical_monitors, stored):
    """Live logical monitors plus remembered ones for panels that are off now.

    build_config takes each monitor's scale and rotation from the reference
    it is handed, and a monitor that is off has none on screen, so turning
    one on fell back to Mutter's preferred scale: undocking brought the
    bottom panel back at 166% under a top panel at 200% (a user's journal,
    2026-10-29: "undocked, bringing the bottom panel back" followed by
    "remembered ... eDP-2 ... scale 1.6666666269302368"). Returns the
    reference and the remembered modes, for build_config's prefer_modes.
    """
    if stored is None or stored.is_mirrored():
        return list(logical_monitors), {}
    lit = set(enabled_connectors(logical_monitors))
    extra = [lm for lm in monitors_xml.as_logical_monitors(stored)
             if not lit & {spec[0] for spec in lm[5]}]
    modes = stored.modes()
    prefer = {spec[0]: modes[spec[0]] for lm in extra for spec in lm[5]
              if modes.get(spec[0]) is not None}
    return list(logical_monitors) + extra, prefer


def stored_now(monitors, properties):
    """The remembered layout for the monitors connected now, or None."""
    try:
        return monitors_xml.stored_for(
            monitors_xml.topology(monitors),
            layout_mode=monitors_xml.layout_mode_name(properties))
    except (monitors_xml.FormatError, OSError):
        return None


def recordable(monitors, logical_monitors, properties, docked, stored):
    """The configuration to remember for what is on screen now.

    Docked and undocked are the SAME monitor set to Mutter (the bottom panel
    stays connected under the keyboard), so there is one entry for both. A
    plain snapshot taken while docked has the bottom panel off, and recording
    it overwrote the stacked layout the user chose undocked, so the next boot
    without the keyboard on the panel could only come back with the bottom
    screen dark (the daemon relights it on a real undock edge, never at
    startup). Seen in a user's journal 2026-10-25: "remembered ... eDP-2 off"
    while docked, then a boot undocked that came up without the stacked
    200% layout.

    So while the dock policy is what keeps the bottom panel off, it is
    recorded as it was last remembered (its scale, rotation and mode), stacked
    under the top panel; everything else is taken from the screen. Mutter
    then restores both panels on an undocked boot, and on a docked one the
    dock policy turns the bottom panel off again within a second. Nothing is
    added when the top panel is off too (external only): undocking does not
    relight the bottom panel then either.
    """
    layout_mode = monitors_xml.layout_mode_name(properties)
    config = monitors_xml.snapshot(monitors, logical_monitors, layout_mode)
    enabled = config.enabled_connectors()
    if (not docked or os.environ.get("ZENDUO_DOCK_POLICY", "1") != "1"
            or BOTTOM not in monitors or BOTTOM in enabled or TOP not in enabled
            or stored is None or stored.is_mirrored() or config.is_mirrored()):
        return config
    if BOTTOM not in stored.enabled_connectors():
        return config  # the bottom panel was off in the remembered layout too
    reference, prefer = remembered_reference(logical_monitors, stored)
    want = order_connectors(enabled + [BOTTOM])
    try:
        logicals = build_config(monitors, reference, properties, want,
                                prefer_modes=prefer)
    except DisplayCtlError:
        return config
    return as_configuration(monitors, logicals, layout_mode)


def remember_current(p, quiet=False):
    """Record the layout Mutter is running as the one for this monitor set."""
    _serial, monitors_raw, logical_raw, properties = get_state(p)
    monitors = parse_monitors(monitors_raw)
    config = recordable(monitors, logical_raw, properties,
                        dock.keyboard_docked(), stored_now(monitors, properties))
    if not config.logicals:
        return False
    try:
        changed = monitors_xml.remember(config)
    except (monitors_xml.FormatError, OSError) as e:
        print(f"displayctl: not remembering this layout: {e}", file=sys.stderr)
        return False
    if changed and not quiet:
        print(f"layout: remembered — {config.describe()}")
    return changed


def layout_show(monitors, logical_monitors, properties, enabled, key, docked):
    layout_mode = monitors_xml.layout_mode_name(properties)
    live = monitors_xml.snapshot(monitors, logical_monitors, layout_mode)
    shown_as = live  # what would be recorded for this screen (see recordable)
    print("monitor set : " + " · ".join(
        monitors_xml.Spec(*spec).describe() for spec in key))
    print("on screen   : " + live.describe())
    print("mode        : " + (detect_layout(monitors, logical_monitors, enabled,
                                            docked) or "custom"))
    try:
        stored = monitors_xml.stored_for(key, layout_mode=layout_mode)
    except monitors_xml.FormatError as e:
        print(f"remembered  : cannot tell — {e}")
        return 0
    if stored is not None:
        shown_as = recordable(monitors, logical_monitors, properties, docked, stored)
    if stored is None:
        print("remembered  : nothing yet for this set — choose a layout and it "
              "is recorded (or `duo layout remember`)")
    elif stored.shape() == shown_as.shape():
        print("remembered  : this layout (it comes back on its own)")
    else:
        print("remembered  : " + stored.describe())
    state = monitors_xml.login_screen_state()
    if state is not None:
        print(f"login screen: {state}" + ("" if state == "in step"
                                          else " (`duo layout login` installs it)"))
    return 0


def cmd_layout(argv):
    verb = argv[0] if argv and not argv[0].startswith("-") else "show"
    flags = [a for a in argv if a.startswith("-")]
    dry_run = "--dry-run" in flags
    quiet = "--quiet" in flags
    unknown = [f for f in flags if f not in ("--dry-run", "--quiet")]
    if unknown:
        raise DisplayCtlError(f"unknown option: {unknown[0]}", 64)
    if verb not in LAYOUT_VERBS:
        raise DisplayCtlError(f"unknown layout '{verb}' — one of: "
                              f"{', '.join(LAYOUT_VERBS)}", 64)

    p = proxy()
    serial, monitors_raw, logical_raw, properties = get_state(p)
    monitors = parse_monitors(monitors_raw)
    enabled = enabled_connectors(logical_raw)
    key = monitors_xml.topology(monitors)
    docked = dock.keyboard_docked()

    if verb == "show":
        return layout_show(monitors, logical_raw, properties, enabled, key, docked)
    if verb == "forget":
        if monitors_xml.forget(key):
            print("layout: forgotten for this monitor set — GNOME's own default "
                  "comes back next time these monitors are connected")
        else:
            print("layout: nothing was remembered for this monitor set")
        return 0
    if verb == "remember":
        if not remember_current(p, quiet=quiet):
            print("layout: already remembered")
        return 0

    internal, external = layout_sets(monitors, docked)
    if verb == "cycle":
        verb = next_layout(detect_layout(monitors, logical_raw, enabled, docked),
                           bool(external))
        if verb is None:
            print("layout: no external monitor connected — nothing to cycle "
                  "(`duo toggle` turns the bottom panel on and off)")
            return 0

    want = {"laptop": internal, "external": external,
            "extend": internal + external, "mirror": internal + external}[verb]
    if not want:
        raise DisplayCtlError(f"REFUSED — '{verb}' would leave no screen on "
                              f"(connected: {', '.join(monitors)})", 2)
    want = order_connectors(want)
    if verb == "mirror":
        logicals = build_mirror_config(monitors, want)
    else:
        logicals = build_config(monitors, logical_raw, properties, want)
    apply_config(p, serial, logicals, dry_run=dry_run)
    if dry_run:
        return 0
    # Same as every other layout command: pause the dock policy so a
    # deliberate choice is not corrected out from under the user.
    dock.write_override(docked, want)
    joiner = "+" if verb == "mirror" else ", "
    print(f"layout: {verb} — {joiner.join(want)}")
    remember_current(p, quiet=quiet)
    return 0


# GNOME Shell's brightness slider has 20 steps (SCALE_VALUE_N_STEPS in
# js/misc/brightnessManager.js, gnome-50 branch, read 2026-10-19).
BRIGHTNESS_STEPS = 20


def brightness_targets(lights, up=None):
    """The SetBacklight values for one brightness-key press: {connector: value}.

    `up=None` is no step at all: every panel is set to the top panel's level
    (`brightness match`).

    `lights` is Mutter's Backlight property. The top panel's level moves by
    one of GNOME Shell's slider steps, and every other active internal panel
    is set to the same fraction so both panels dim together. Both go through
    Mutter rather than sysfs: Mutter only notices backlight changes made
    through it or announced by udev, and GNOME Shell's slider follows the
    brightest panel Mutter knows of, so a panel set behind its back pins the
    slider at its old level.
    """
    def fraction(light):
        return (light["value"] - light["min"]) / (light["max"] - light["min"])

    usable = {light["connector"]: light for light in _active_panels(lights)}
    if TOP not in usable:
        return {}
    step = 0.0 if up is None else 1.0 / BRIGHTNESS_STEPS
    target = fraction(usable[TOP]) + (step if up else -step)
    target = min(1.0, max(0.0, target))
    return {connector: round(light["min"] + target * (light["max"] - light["min"]))
            for connector, light in usable.items()}


# Where the kernel lists backlight devices. A module constant so the tests can
# point it at a fake tree.
SYS_BACKLIGHT = "/sys/class/backlight"
# How long a panel's own device may lag what Mutter reports before the two are
# called different: Mutter reads sysfs again on the udev change event.
BINDING_SETTLE_SECONDS = 1.0


def _read_int(path):
    try:
        with open(path) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def native_backlight(connector, root=None):
    """The backlight device the kernel registered for `connector`, or None.

    Mutter's own rule for a match (meta_udev_backlight_find_for_connector in
    src/backends/meta-udev.c, gnome-50 branch, read 2026-11-16): type "raw",
    and the parent is the DRM connector named card<N>-<connector>. On this
    laptop that is intel_backlight for eDP-1 and card1-eDP-2-backlight for
    eDP-2 (docs/HARDWARE.md).
    """
    root = root or SYS_BACKLIGHT
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return None
    parent_name = re.compile(r"card\d+-" + re.escape(connector))
    for name in names:
        device = os.path.join(root, name)
        try:
            with open(os.path.join(device, "type")) as f:
                kind = f.read().strip()
        except OSError:
            continue
        parent = os.path.basename(os.path.dirname(os.path.realpath(device)))
        if kind == "raw" and parent_name.fullmatch(parent):
            return device
    return None


def backlight_mismatch(light, level, max_brightness):
    """True when Mutter's backlight for a panel is not that panel's device.

    `light` is the panel's entry in Mutter's Backlight property; `level` and
    `max_brightness` are read from the panel's own sysfs device. Mutter
    takes its max straight from the device it drives and its value from that
    device's brightness, clamped to [min, max] (meta-backlight-sysfs.c,
    gnome-50, read 2026-11-16), so either differing means it drives another.

    Why it happens: Mutter binds every monitor's backlight again on each
    monitor change, and only finds eDP-2's own device if the kernel already
    calls the connector enabled. A panel that is still being switched on is
    not, and an internal panel then falls back to the first raw device:
    intel_backlight, the top panel's. Its slider then moves the top panel
    and the bottom one stays put (user report with an external monitor,
    2026-11-16). The maxima differ on this laptop (400 against 255, measured
    2026-10-19), so the max alone gives it away.
    """
    if level is None or max_brightness is None:
        return False  # nothing to compare against
    if light["max"] != max_brightness:
        return True
    return light["value"] != min(light["max"], max(light["min"], level))


def _active_panels(lights):
    return [light for light in lights
            if light.get("connector") in (TOP, BOTTOM) and "value" in light
            and light.get("active", True) and light["max"] > light["min"]]


def _read_backlights(bus):
    try:
        reply = bus.call_sync(
            BUS_NAME, OBJ_PATH, "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", (BUS_NAME, "Backlight")), GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE, -1, None)
        return reply.unpack()[0]
    except GLib.Error as e:
        raise DisplayCtlError(f"cannot read Mutter's Backlight property: {e.message}", 1)


def misbound_panels(bus, root=None, sleep=time.sleep):
    """Connectors whose slider Mutter has tied to another panel's device."""
    deadline = time.monotonic() + BINDING_SETTLE_SECONDS
    while True:
        _serial, lights = _read_backlights(bus)
        wrong = []
        for light in _active_panels(lights):
            device = native_backlight(light["connector"], root)
            if device is None:
                continue
            if backlight_mismatch(light,
                                  _read_int(os.path.join(device, "brightness")),
                                  _read_int(os.path.join(device, "max_brightness"))):
                wrong.append(light["connector"])
        if not wrong or time.monotonic() >= deadline:
            return wrong
        sleep(0.1)


def current_logicals(monitors, logical_monitors):
    """The layout on screen now, in ApplyMonitorsConfig's shape, unchanged."""
    return [(x, y, scale, transform, primary,
             [(connector, pick_mode(monitors[connector])["id"], {})
              for (connector, *_spec) in assigned])
            for (x, y, scale, transform, primary, assigned, _props) in logical_monitors]


def ensure_backlights_bound(bus):
    """Re-apply the current layout if Mutter drives a panel's slider elsewhere.

    Re-applying changes nothing on screen, but Mutter binds the backlights
    again while every panel is already lit, and then finds each one's own.
    True when it had to: the caller then knows the panel's level drifted.
    """
    wrong = misbound_panels(bus)
    if not wrong:
        return False
    print(f"displayctl: Mutter's slider for {', '.join(wrong)} is not driving that "
          f"panel's own backlight — re-applying the current layout so it looks again",
          file=sys.stderr)
    reapply_current()
    wrong = misbound_panels(bus)
    if wrong:
        raise DisplayCtlError(f"Mutter still drives the slider for {', '.join(wrong)} "
                              f"into another panel's backlight", 1)
    return True


def reapply_current():
    """Apply the layout on screen again, unchanged.

    Nothing moves, but Mutter rebuilds its monitors and emits monitors-changed,
    and two things are redone on it: Mutter binds each panel's backlight, and
    GNOME Shell builds its brightness scales from scratch.
    """
    p = proxy()
    serial, monitors_raw, logical_raw, _properties = get_state(p)
    apply_config(p, serial, current_logicals(parse_monitors(monitors_raw), logical_raw))


def cmd_brightness(args):
    """Step both panels' backlight through Mutter's SetBacklight.

    GNOME 49 removed org.gnome.SettingsDaemon.Power.Screen (read from
    gnome-shell's data/dbus-interfaces on the gnome-50 branch, 2026-10-19) and
    GNOME Shell offers no D-Bus method to step brightness, so the keys go to
    Mutter directly. GNOME Shell sees the change, moves its slider and shows
    its OSD (backlights-changed in js/misc/brightnessManager.js) -- VERIFY-ON-HW.
    """
    if args not in (["up"], ["down"], ["match"], ["check"]):
        print(__doc__, file=sys.stderr)
        return 64
    _require_gi()
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error as e:
        raise DisplayCtlError(f"cannot reach the session bus: {e.message}", 1)
    if args[0] in ("match", "check"):
        # Both run when the bottom panel has just come on, which is exactly
        # when Mutter may have tied its slider to the top panel's device.
        # While it was tied, every key press and slider move went to the top
        # panel only, so the bottom one is at a stale level: a check that had
        # to rebind matches it too, or the panels stay apart for good (GNOME
        # 50 scales each panel's own level by the slider).
        if ensure_backlights_bound(bus) and args[0] == "check":
            args = ["match"]
    serial, lights = _read_backlights(bus)
    if args[0] in ("match", "check") and BOTTOM not in {
            light["connector"] for light in _active_panels(lights)}:
        # Just switched on, Mutter may not list it as active yet: fail so
        # the caller can retry or fall back.
        raise DisplayCtlError(f"Mutter has no active backlight on {BOTTOM} yet", 1)
    if args[0] == "check":
        return 0
    targets = brightness_targets(lights, up={"up": True, "down": False}.get(args[0]))
    if not targets:
        raise DisplayCtlError(f"Mutter has no controllable backlight on {TOP}", 1)
    for connector, value in targets.items():
        try:
            bus.call_sync(BUS_NAME, OBJ_PATH, BUS_NAME, "SetBacklight",
                          GLib.Variant("(usi)", (serial, connector, value)), None,
                          Gio.DBusCallFlags.NONE, -1, None)
        except GLib.Error as e:
            raise DisplayCtlError(f"SetBacklight {connector} failed: {e.message}", 1)
    if args[0] == "match":
        # Equal levels are not enough on their own. GNOME Shell keeps a scale
        # per panel and a ratio between them (scaleFactor in
        # js/misc/brightnessManager.js, gnome-50 branch, read 2026-12-12), and
        # it works those ratios out only when its monitors change or the user
        # drags one panel's own slider: a SetBacklight moves the panel and
        # leaves the old ratio in place. The next brightness key multiplies
        # the old ratio back in, and a panel that had no scale (not yet active
        # when the Shell last looked) is not moved by the keys at all. User
        # report 2026-12-07 and 2026-12-12: the bottom panel stayed at 100%
        # and then at 90% through dozens of key presses. Re-applying the same
        # layout makes the Shell build its scales again from two equal panels
        # (VERIFY-ON-HW that an unchanged ApplyMonitorsConfig emits
        # monitors-changed; the rebind above relies on the same thing).
        reapply_current()
        ensure_backlights_bound(bus)
    return 0


def cmd_state(as_json):
    p = proxy()
    serial, monitors_raw, logical_raw, properties = get_state(p)
    monitors = parse_monitors(monitors_raw)
    enabled = enabled_connectors(logical_raw)
    if as_json:
        print(json.dumps({
            "serial": serial,
            "enabled": enabled,
            "layout_mode": int(properties.get("layout-mode", 1)),
            "monitors": monitors,
            "layout": current_layout(logical_raw),
        }, indent=2))
        return
    for connector, mon in monitors.items():
        mode = pick_mode(mon)
        state = "ENABLED" if connector in enabled else "disabled"
        print(f"{connector:8s} {state:8s} {mode['width']}x{mode['height']}@{mode['refresh']:.0f} "
              f"vendor={mon['vendor']} product={mon['product']}")


def run(argv):
    if not argv:
        print(__doc__, file=sys.stderr)
        return 64
    cmd, args = argv[0], argv[1:]

    # `layout` parses its own verb and flags, so it has to see them as given.
    # Stripping --dry-run here first made `duo layout laptop --dry-run` apply
    # the layout for real (2026-09-12) — the one bug a dry run must never have.
    if cmd == "layout":
        return cmd_layout(args)
    if cmd == "brightness":
        return cmd_brightness(args)

    dry_run = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]

    if cmd == "state":
        cmd_state(as_json="--json" in args)
        return 0

    p = proxy()
    serial, monitors_raw, logical_raw, properties = get_state(p)
    monitors = parse_monitors(monitors_raw)
    enabled = enabled_connectors(logical_raw)

    if cmd == "top":
        want = [TOP]
    elif cmd == "bottom":
        want = [BOTTOM]
    elif cmd == "both":
        want = [TOP, BOTTOM]
    elif cmd == "toggle":
        # Toggles the BOTTOM panel and nothing else — whatever is already on
        # stays on. Asserting [TOP, BOTTOM] here meant the second-screen Fn key
        # also switched the laptop display on, which is wrong when the user is
        # running external-only.
        want = [c for c in enabled if c != BOTTOM]
        if BOTTOM not in enabled:
            want.append(BOTTOM)
        elif not want:
            want = [TOP]  # R10: toggling off the only enabled panel would blank it
    elif cmd == "only":
        want = args
    else:
        print(__doc__, file=sys.stderr)
        return 64

    # External monitors are left alone: keep any currently-enabled connector
    # that is not one of the two internal panels. NOT for `only`, whose
    # documented contract is "enable exactly these connectors" — re-adding
    # externals there meant no command could ever turn an external off.
    if cmd != "only":
        external = [c for c in enabled if c not in (TOP, BOTTOM) and c not in want]
        want = want + external

    want = order_connectors(want)
    # A panel switched on comes back as it was last remembered, not at
    # Mutter's preferred scale.
    reference, prefer = remembered_reference(logical_raw,
                                             stored_now(monitors, properties))
    logicals = build_config(monitors, reference, properties, want,
                            prefer_modes=prefer)
    apply_config(p, serial, logicals, dry_run=dry_run)
    if not dry_run:
        # A hand-issued layout outranks the dock policy until the keyboard is
        # docked or undocked — otherwise `duo bottom` (or the second-screen Fn
        # key) while docked would be reverted by watch-displays within a frame.
        dock.write_override(dock.keyboard_docked(), want)
        print(f"displayctl: enabled {', '.join(want)}")
    return 0


def main(argv):
    try:
        return run(argv)
    except DisplayCtlError as e:
        print(f"displayctl: {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
