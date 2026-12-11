# Linux on the ASUS Zenbook Duo (2024)

Everything Windows does on the Zenbook Duo UX8406MA that Linux does not do
out of the box, as one installable, customisable project: the bottom screen
switches off when the keyboard is docked on it and back on when you lift it,
the detachable keyboard's Fn/media row and backlight work over USB and
Bluetooth, the speakers get the voicing they have under Windows, the battery
charge limit sticks, the touchpad rejects your palm while you type, and the
OLED flicker is gone.

[![ci](https://github.com/Toldry/linux-on-zenbook-duo/actions/workflows/ci.yml/badge.svg)](https://github.com/Toldry/linux-on-zenbook-duo/actions/workflows/ci.yml)

> **Status:** in daily use since July 2026 (GNOME, Wayland), installed on
> Ubuntu 24.04.4 and now on Ubuntu 26.04.1 LTS,
> extracted from a personal dotfiles repo in September 2026. Pre-1.0: the
> interfaces may still move, and only one machine has run it so far. If you
> have a Duo, please try it and open an issue with `duo report` attached —
> the goal is to support as many Duos, distros and desktops as possible.
> See [docs/PLAN.md](docs/PLAN.md) for where this is going.

> **This is a fork** of
> [JowiAoun/linux-on-zenbook-duo](https://github.com/JowiAoun/linux-on-zenbook-duo).
> Since October 2026 it has added the GNOME window (`duo gui`, F12), Fn-lock,
> the mic-mute light and Fn+F as MyASUS does them, F8 swapping windows
> between the panels, and a kit for watching what the ASUS software does on
> Windows ([docs/WINDOWS-RE.md](docs/WINDOWS-RE.md)). Its goal is the same
> Windows parity, pursued by copying what MyASUS does; [CHANGELOG.md](CHANGELOG.md)
> lists every change.

## What works

| Feature | Windows | Here | Verified |
|---|---|---|---|
| Bottom panel off while the keyboard is docked, on when lifted; survives suspend, hotplug, lock, GNOME Settings changes | ScreenXpert | `duo watch-displays` | ✅ on hardware, daily since 2026-07-23 |
| Manual panel control that never blanks the machine; Win+P layouts (external only, mirror) are respected | Win+P | `duo top/bottom/both/toggle` | ✅ |
| Fn/media keys: brightness (with GNOME's OSD, both panels), second-screen key, keyboard-backlight key; volume/mute are native | ASUS driver | `duo watch-fn` (sends the same handshake the kernel driver would) | ✅ USB and Bluetooth |
| F7 opens a terminal, F8 toggles dark mode, F12 opens the duo window | — | `duo hotkeys`, `duo watch-fn` | ✅ F7 · 🧪 F8, F12 |
| Keyboard backlight 0–3, remembered and restored after dock/undock/resume | ASUS driver | `duo kb-backlight` | ✅ |
| Bottom panel brightness follows the top panel | ASUS driver | brightness keys, `duo sync-backlight`, optional `duo watch-backlight` | ✅ |
| Battery charge limit (e.g. 80 %) re-applied at every login | MyASUS | `duo bat-limit`, `BATTERY_LIMIT` in the config | ✅ |
| Speaker voicing: high-pass, bass psychoacoustics, staged compressor, limiter | harman/kardon APO | `duo speaker-dsp` (EasyEffects chain, one definition for Nix and non-Nix) | ✅ measured, see [nix/audio.nix](nix/audio.nix) |
| Sound survives an app asking for a tiny buffer, instead of the device wedging and silencing everything (Roblox does it; browser video stalls with it) | — | a PipeWire buffer floor, on by default (`zenduo.audioBufferFloor`) | ✅ measured 2026-09-19 |
| Bluetooth earbuds stay in stereo when Discord or a browser opens the microphone, instead of every app dropping to mono phone quality | Windows keeps "Headset" and "Headphones" apart and never switches on its own | a WirePlumber policy, on by default (`zenduo.bluetoothStereo`) | ✅ measured 2026-09-20 |
| The audio server keeps its realtime priority when the login beats rtkit | n/a | a unit drop-in that waits for rtkit, on by default (`zenduo.audioRealtime`) | ✅ measured 2026-09-20 |
| Loud notice when the speaker amps come up unprotected after a Windows Fast-Startup boot | — | `duo-cs35l41-check` system service | ✅ |
| Palm rejection on the detachable touchpad while typing | ASUS driver | libinput quirk + GNOME's disable-while-typing | ✅ |
| No OLED flicker | ASUS driver | `i915.enable_psr=0` on the kernel command line | ✅ |
| Touch and pen land on the panel you touch (GNOME alone sends both panels' touch to the top one) | Windows | `duo watch-displays` pins them at login (`TOUCH_MAPPING`), `duo set-tablet-mapping` by hand (GNOME 46+) | 🧪 cause read from Mutter's source; not yet applied on hardware |
| Auto-rotation (tent, book, portrait) | ScreenXpert | `duo watch-rotation` | 🧪 logs orientation only |
| Read-only hardware probe, safe on a live USB — the install gate | — | `duo doctor` | ✅ |

The full Windows-parity matrix, including what is deliberately out of scope,
is in [docs/FEATURES.md](docs/FEATURES.md).

## Requirements

- **ASUS Zenbook Duo (2024) UX8406MA.** Later variants (UX8406CA) share the
  chassis and most of this should apply; report what does not.
- **A kernel ≥ 6.11.** Below that, detaching the keyboard sends a spurious
  rfkill press that kills Wi-Fi. Ubuntu 26.04 ships 7.0 (and 24.04.4's HWE
  kernel moved to it too).
- **GNOME on Wayland** for the display features (they talk to Mutter's
  `org.gnome.Mutter.DisplayConfig`, the same API GNOME Settings uses; GNOME 46
  or newer for touch mapping). Keyboard, backlight, battery and audio work on
  any desktop. Other compositors are on the roadmap (docs/PLAN.md, phase N).
- **Tested on Ubuntu 26.04.1 LTS**, and on 24.04.4 before that. The
  installer also knows Fedora and Arch package names, untested — see [docs/PLAN.md](docs/PLAN.md) phase M.

## Install

```bash
sudo apt install -y git            # the one prerequisite on Ubuntu
git clone https://github.com/Toldry/linux-on-zenbook-duo ~/linux-on-zenbook-duo
cd ~/linux-on-zenbook-duo
./install.sh                       # asks for your password once; safe to re-run
```

That does two things, both idempotent (a second run reports "up to date"):

1. **Root half** (`sudo`, [system/](system/)): installs the few packages the
   tooling needs (`python3-gi`, `iio-sensor-proxy`, `inotify-tools`, …), on
   Ubuntu keeps the HWE kernel plus the GA kernel as a fallback, adds
   `i915.enable_psr=0` to GRUB, puts `duo` and `duo-cli` in `/usr/local/bin`, installs
   the udev rules that let the keyboard tooling run unprivileged, a 50-line
   root helper with a sudoers rule scoped to that one binary, the libinput
   palm-rejection quirk, and the speaker-amp reporter.
2. **User half** (you, no root): writes `~/.config/zenduo/zenduo.conf`,
   installs the `duo-*` systemd user units, and starts the default features
   (`watch-displays`, `watch-fn`).

Preview everything without changing anything: `./install.sh --dry-run`.
Every flag: `./install.sh --help`. Reboot if the kernel or GRUB changed.

**Before installing on a fresh machine**, or from a live USB, run the
read-only probe — it is the gate the whole project was installed behind:

```bash
bin/duo-cli doctor    # no dependencies beyond bash; safe anywhere
```

Installing Ubuntu next to Windows on this machine has its own traps (five
factory partitions, BitLocker, a shrink wall at `$MFT`, an installer that
cannot use a pre-made LUKS container). They are written up in
[docs/install/](docs/install/README.md).

## Customise

Everything is a feature you can turn on or off, or a knob you can set.

```bash
duo features                       # what is installed, enabled, running
duo enable watch-backlight         # start a feature now and at every login
duo disable watch-fn
duo config                         # the effective knobs
duo config set BATTERY_LIMIT 80    # then: duo enable bat-limit
```

Knobs live in `~/.config/zenduo/zenduo.conf` ([annotated example](config/zenduo.conf.example)):

| Key | Default | What |
|---|---|---|
| `APPLY_METHOD` | `temporary` | How layouts are handed to Mutter. `persistent` was verified on hardware and rejected as a daemon default: GNOME asks "Keep display settings?" on every dock, undock and resume |
| `BATTERY_LIMIT` | empty | Charge-limit percentage (20–100) the `bat-limit` feature applies at login |
| `BACKLIGHT_SOURCE` / `BACKLIGHT_TARGET` | `intel_backlight` / auto | Which backlight brightness is copied from and to |
| `KB_BACKLIGHT_RESTORE` | `1` | Restore the keyboard backlight level after the keyboard re-enumerates |
| `KB_BACKLIGHT_IDLE_OFF` | `30` | Seconds without a key press before the backlight goes dark while the keyboard is on Bluetooth (the next key brings it back); `0` = never |
| `KB_BACKLIGHT_BT_DARK` | `1` | On Bluetooth, start every connection with the backlight off; F4 lights it. Docked, the remembered level comes back |
| `KB_BACKLIGHT_DIM_MINUTES` | `10` | On Bluetooth, step a lit backlight one level dimmer every this many minutes, down to off; F4 restarts the count; `0` = never |
| `DOCK_POLICY` | `1` | `0` keeps `watch-displays` running but makes it watch without acting |
| `REMEMBER_LAYOUT` | `1` | Remember the display layout per set of connected monitors and let GNOME restore it (see below) |
| `LOGIN_SCREEN_LAYOUT` | `1` | Give the GDM greeter the same layouts, so the password prompt is on the monitor you were using |
| `F7_TERMINAL` | `1` | F7 (which types Super+P) opens a terminal instead of GNOME's display switcher; a Super+P typed by hand still opens the switcher |
| `F8_DARK_MODE` | `1` | F8 toggles dark mode; `0` swaps the windows between the panels, as under Windows (`duo swap-screens`, a GNOME Shell extension) |
| `F11_TOUCHPAD` | `0` | F11 turns the touchpad on and off (`duo touchpad toggle`) instead of opening the emoji picker |
| `F12_GUI` | `1` | F12 (the MyASUS key) opens the duo window, and closes it when it is focused |

System-level features are flags on the installer, so they can be switched
later with the same command that installed them:

```bash
sudo ./install.sh --system --no-psr-fix          # keep Panel Self Refresh on
sudo ./install.sh --system --no-palm-rejection
sudo ./install.sh --system --no-amp-check
sudo ./install.sh --system --no-hwe-kernel        # Ubuntu: leave the kernel alone
```

The speaker chain is opt-in — the numbers are measured on one unit and
documented, but taste is yours:

```bash
./install.sh --user --speaker-dsp     # or: duo speaker-dsp install
duo speaker-dsp status
```

## The layout comes back, like it does on Windows

Windows keeps a display configuration for each *set* of connected monitors and
restores it when that set comes back. GNOME has the same database and restores
it just as early — but it only ever wrote it when you went through Settings and
clicked "Keep changes". A layout chosen with Super+P was forgotten the moment
the connectors were re-probed, so opening the lid on an external-monitor setup
came back to GNOME's fallback (every screen on, laptop panel primary) and the
password prompt appeared on the laptop screen.

So `duo watch-displays` records it. Whatever is on screen when things settle
becomes the layout for the monitors that are connected, written into GNOME's
own `~/.config/monitors.xml` — no re-apply, so no flicker and no "Keep display
settings?" countdown, and GNOME restores it before anything is drawn. Plug the
monitor back in tomorrow and you get the same screens, positions, scales and
primary. Unplug it and you get the layout you use without it.

```bash
duo layout                  # what is on screen, what comes back, the login screen
duo layout external         # the four Win+P layouts, remembered as you pick them
duo layout cycle            # step through them, Windows' order
duo layout forget           # stop remembering this particular monitor set
```

The greeter runs its own session with its own copy of that file, which is why
the sign-in prompt used to sit on the laptop panel regardless. After a layout
changes, the same layouts are installed for it (`LOGIN_SCREEN_LAYOUT=1`, via
the root helper — the greeter's own file is kept as
`monitors.xml.zenduo-backup` and `./uninstall.sh --system` puts it back).

Docked and undocked are the same set of monitors to GNOME, so they share one
remembered layout. While docked, the bottom panel is kept in it as it was
last time it was on, so docking never erases the stacked layout you use
without the keyboard on the panel.

Each set of monitors keeps its own arrangement: an external to the left of,
above or to the right of the laptop, or the panels side by side, comes back
exactly where you put it. The same monitor on another port (HDMI-1 or a USB-C
`DP-2`) is a different set to GNOME, so it is arranged once per port.

Two things are deliberately not remembered: a layout you nudged with
`duo top/bottom/both/toggle` or the second-screen key, because those lapse at
the next dock change by design, and anything applied while the daemon is
backing off from a layout fight. `REMEMBER_LAYOUT=0` turns the whole thing off
and leaves `monitors.xml` alone.

## The screen

`duo` on its own opens a screen with everything above in one place. It runs
on the python3 Ubuntu ships, curses included, and needs nothing else.

```
duo                      # open it
duo --snapshot logs      # one frame of a view as plain text, for a bug report
```

Six views, picked with `1`-`6` or Tab:

- **Overview**: panels, keyboard, dock policy, backlights, laptop and keyboard
  battery, battery limit,
  speaker amps, every daemon's state, and the last warnings and errors from
  the journal. `k` sets the keyboard backlight, `b` the battery limit,
  `a` enforces the dock policy once, `B` switches the Bluetooth headset
  between stereo and its own mic, `R` restarts the daemons. The problem list
  takes the arrow keys and Enter; `l` opens the same lines in Logs and `c`
  clears them.
- **Services**: each feature with its unit state, restart count and last exit
  code, and the recent errors from that unit alone. `e` enable, `d` disable,
  `r` restart, `s` start or stop, `l` its logs. System features show the
  installer command instead of running anything as root.
- **Settings**: every knob in `zenduo.conf` with what it does, edited in place
  (toggles, choice lists, checked prompts) and written by `duo-cli config
  set`. When the knob's daemon is running, the screen offers the restart.
- **Displays**: what Mutter runs now, what is remembered for these monitors,
  and the panel and layout verbs.
- **Doctor**: `duo-cli doctor` coloured, with a problems-only filter.
- **Logs**: the zenduo journal live, per unit or all, errors only, filtered,
  plus the kernel's Duo-related lines. Enter opens an entry in full. `c` hides
  everything on screen, here and on Overview, and `C` brings it back; the
  journal itself is journald's and duo only reads it.

Every action is a `duo-cli` or `systemctl --user` command; the status line
shows what it printed and a failure opens the full output. `?` lists the keys
of the view you are on.

## The window

The same things in a GNOME window: `duo gui`, **Zenbook Duo** in the app
grid, or **F12**. Press F12 again while the window has focus and it closes.

- **Overview**: the panels, keyboard, backlights, laptop and keyboard battery
  and battery limit; buttons
  for the panel sets, the four Win+P layouts and brightness; dark style and
  the keyboard backlight level; the last problems from the journal.
- **Features**: every daemon with its state and an on/off switch
  (`duo enable/disable`) and a restart button; the speaker chain; the system
  features with the installer flag that changes them.
- **Settings**: every knob. When the daemon that reads it is running, the
  window offers to restart it.
- **Logs** and **Doctor**: the zenduo journal, and `duo doctor` coloured,
  each with a button that copies what is shown.

Failures pop up with what the command said; a click that worked just shows
its result on the page. The **About** page (and the link under Overview) leads
to this repository.

Like the screen, it changes nothing itself: every button is a `duo-cli` or
`systemctl --user` command, and its toast says what that command printed. It
needs GTK 4 and libadwaita for python, which the root half installs
(`python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` on Ubuntu). `duo gui --page logs`
opens on a page.

F12 is read by `watch-fn` as the vendor report `5a 86`, the code the kernel's
hid-asus driver calls the MyASUS key. If F12 does nothing, `duo log` names the
code the key sent, and `duo fn-map` maps it.

### Updating

`duo` runs from a **copy** in `/usr/local/lib/zenduo`, not from your
checkout, so a `git pull` alone changes nothing that runs. Update with:

```bash
cd ~/linux-on-zenbook-duo
git pull
./install.sh
```

`./install.sh` copies the new code into place (it asks for your password
once), installs the window's launcher, and restarts any running `duo-*`
daemon that started before the code it runs was written, so new keys work
without logging out. To check that the copy is current:

```bash
diff -rq --exclude=__pycache__ ~/linux-on-zenbook-duo/lib /usr/local/lib/zenduo/lib && echo up to date
```

If you change the code often, `sudo ./install.sh --system --dev` links
`/usr/local/lib/zenduo` to the checkout instead of copying it.

## Commands

Every command is `duo-cli <command>`; `duo <command>` runs the same thing.

```
duo doctor                 full read-only hardware probe — safe anywhere, incl. a live USB
duo status                 quick glance: panels, keyboard, backlight, battery limit
duo features               every feature with its installed/enabled/running state
duo enable|disable <f>     turn a feature on/off (and start/stop it now)
duo config [get K|set K V] the knobs in ~/.config/zenduo/zenduo.conf
duo gui [--toggle]         the window (F12); --toggle closes it when it is focused
duo theme [toggle]         light or dark style (F8)
duo terminal               open the default terminal (F7)
duo touchpad [toggle]      touchpad on or off (F11 with F11_TOUCHPAD=1)
duo top|bottom|both        enable that panel set (refuses to disable everything);
                           pauses the dock policy until the keyboard docks/undocks
duo toggle                 bottom panel on <-> off, leaving every other output alone
duo layout [show]          what is on screen, what comes back, and where the login screen is
duo layout laptop|external|extend|mirror     the four Win+P layouts, remembered
duo layout cycle           step through those four in Windows' order
duo layout remember|forget record what is on screen / drop it for these monitors
duo layout login           give the login screen the same layouts (needs the root helper)
duo watch-displays         daemon: bottom panel off while docked, back on when lifted
duo apply-displays         enforce that policy once, now (drops any manual override)
duo sync-backlight         copy the top panel's backlight percentage to the bottom panel
duo watch-backlight        daemon: keep the bottom backlight synced
duo kb-init                send the ASUS handshake that enables Fn/media-key reporting;
                           only reports success if the keyboard echoes it back
duo watch-fn               daemon: re-init the keyboard on connect/resume + act on media keys
duo kb-backlight 0..3      keyboard backlight — native LED if the kernel has it, else HID
duo kb-backlight --show    print the remembered level
duo bat-limit [20..100]    battery charge-limit threshold (no value = the config's)
duo speaker-dsp <cmd>      install | status | uninstall | seed | preset
duo audio                  what plays where, and which profile the Bluetooth headset is on
duo audio stereo|headset   put the headset on A2DP (stereo) or on its own mic (mono 16 kHz)
duo audio profiles         every profile it offers; `duo audio profile NAME` picks any of them
duo set-tablet-mapping     pin each panel's touch and pen to that panel (GNOME 46+)
duo set-tablet-mapping --show       what GNOME's setting says now, and what would be written
duo set-tablet-mapping --identify   touch the bottom screen; says which controller answered
duo watch-rotation         EXPERIMENTAL: log accelerometer orientation events
duo fn-probe               inventory what the Fn keys actually emit (raw hex)
duo fn-map [--show]        guided wizard: press each key -> key->report map
duo watch-input            (root) decode key events from the keyboard + Asus WMI hotkeys
duo report                 doctor + status + journals, for a bug report
duo log                    follow the zenduo journal
```

## Nix and home-manager

The repo is a flake. The package runs on any machine with Nix:

```bash
nix run github:Toldry/linux-on-zenbook-duo -- doctor
```

The home-manager module generates the same user units and config
declaratively (the root half is still `sudo ./install.sh --system` once from
a checkout — home-manager cannot write udev rules):

```nix
# flake.nix
inputs.zenbook-duo = {
  url = "github:Toldry/linux-on-zenbook-duo";
  inputs.nixpkgs.follows = "nixpkgs";
};
# a home-manager module
{ inputs, ... }: {
  imports = [ inputs.zenbook-duo.homeManagerModules.default ];
  zenduo = {
    enable = true;
    batteryLimit = 80;
    speakerDsp = true;      # also installs EasyEffects from nixpkgs
    # repoPath = "/home/me/linux-on-zenbook-duo";   # run the daemons from a live checkout
  };
}
```

All options: [nix/home-manager.nix](nix/home-manager.nix). A full host example:
[nix/examples/host.nix](nix/examples/host.nix). This is how the upstream
author's dotfiles ([JowiAoun/dome](https://github.com/JowiAoun/dome)) consume it.

## Troubleshooting

- **The wrong layout comes back after opening the lid, or the password prompt
  is on the wrong screen.** `duo layout` says what is remembered for the
  monitors you have connected. If it says nothing is, choose the layout you
  want once (`duo layout external`, GNOME Settings, or Super+P) and it is
  recorded. If the sign-in screen is still wrong, `duo layout login` installs
  the layouts for the greeter and reports why if it cannot — that needs
  `sudo ./install.sh --system` once, for the root helper.
- **Bottom screen stays lit under the docked keyboard.** `duo status` says
  whether the dock policy is paused by a manual layout (`duo apply-displays`
  resumes it) and whether `duo-watch-displays` is running (`duo features`).
- **Keyboard stops working while docked; `duo status` says its USB link is
  DEAD.** It enumerated but the kernel could not configure it (`journalctl -k`
  shows `can't set config #1, error -71`, usually after a burst of xhci
  resets). Lift it off the pogo pins and re-seat it — nothing in software
  recovers that link. `duo doctor` and `duo log` name the state.
- **Media keys do nothing.** `duo log` while pressing one. "hotkey mode not
  confirmed" means the handshake never landed — re-dock the keyboard; if it
  persists, `duo fn-probe` and attach the output to an issue. `duo toggle`
  saying *python3-gi missing*: your `python3` is a Nix/pyenv one; `duo` pins
  `/usr/bin/python3`, set `DUO_PYGI` if yours lives elsewhere.
- **Sound is harsh and distorted after booting from Windows.** The CS35L41
  amps failed their power-up handshake; you get a desktop notification. Shut
  down fully (not a reboot). To stop it recurring, disable Fast Startup in
  Windows: `powercfg /h off` as Administrator. Details:
  [docs/HARDWARE.md](docs/HARDWARE.md#speakers).
- **Speakers go silent mid-session but earbuds still work.** The speaker PCM
  is stuck in an XRUN loop it cannot leave; `journalctl --user -u pipewire`
  shows `snd_pcm_avail after recover: Broken pipe` repeating. Restart the
  audio server — no root needed:

      systemctl --user restart wireplumber pipewire pipewire-pulse

  Wine and FMOD apps need restarting afterwards to get their streams back.
  What triggers it is a stall long enough to underrun a 682 ms buffer, which
  in practice means the machine is swapping: check `free -h` and
  `cat /proc/pressure/io` before blaming the driver. Details:
  [docs/HARDWARE.md](docs/HARDWARE.md#speakers).
- **Sound on Bluetooth earbuds turns to mono phone quality (static,
  muffled) when a call or a game with voice chat starts, and comes back
  after.** WirePlumber moved the earbuds to their headset profile because a
  voice app opened the microphone. `duo doctor` says which device is on it
  and `duo audio stereo` puts it back; install the policy that stops the
  switch with `./install.sh --user`. Details:
  [docs/HARDWARE.md](docs/HARDWARE.md#speakers).
- **Touching the bottom screen moves things on the top screen.** GNOME
  guessed the mapping and put both touchscreens on the top panel. Run
  `duo set-tablet-mapping`; it takes effect at once, no re-login. With
  `TOUCH_MAPPING=1` (the default) `duo-watch-displays` does the same at every
  start. If touches then land on the wrong screens the other way round, run
  `duo set-tablet-mapping --identify` and open an issue with its output.
  Details: [docs/HARDWARE.md](docs/HARDWARE.md#displays).
- **Wi-Fi drops when the keyboard is detached.** Kernel < 6.11. `duo doctor`
  warns about it.
- **Pairing the keyboard over Bluetooth.** Detach it, slide the switch on its
  left edge on, then **hold F10 for 4–5 s** until the light flashes blue
  rapidly — the switch alone does not advertise. Remove any stale Windows
  pairing first.
- **Anything else:** `duo report > report.txt` and open an issue with it.

## Repository layout

```
bin/duo-cli              the CLI (bash); every feature is a subcommand
bin/duo                  the screen (python, curses); `duo <command>` runs `duo-cli <command>`
lib/duo_tui.py           the screen's views; lib/duo_model.py reads for it and acts through duo-cli
lib/duo_gui.py           the window (GTK 4 + libadwaita), the same model behind it
lib/*.py                 the daemons and helpers (python3, stdlib + PyGObject for Mutter)
lib/conf.sh              the config-file reader
helper/zenduo-helper     the ONLY root code: two validated verbs, 50 lines
system/                  the root half: idempotent scripts + lib.sh, run by install.sh
systemd/user/            the duo-* user units install.sh copies into place
config/                  annotated zenduo.conf example, the window's .desktop launcher
presets/easyeffects/     the speaker preset, generated from lib/speaker_dsp.py
nix/                     flake package + home-manager module
tests/                   bash + python unit tests (make test)
windows/                 run on Windows: capture what the ASUS software does (docs/WINDOWS-RE.md)
docs/                    PLAN (A–Z), HARDWARE, FEATURES, DESIGN, WINDOWS-RE, install guide, research
```

Design rules — fail-safe, native-first, poll-don't-storm, prove-don't-assume —
are in [docs/DESIGN.md](docs/DESIGN.md); hardware facts (USB ids, HID report
lengths, backlight devices, the amp story) in [docs/HARDWARE.md](docs/HARDWARE.md);
the plan from here to 1.0 and beyond in [docs/PLAN.md](docs/PLAN.md).

## Prior art and licensing

MIT (see [LICENSE](LICENSE)). This is an original implementation that owes
its feature list to two projects worth crediting:

- [alesya-h/zenbook-duo-2024-ux8406ma-linux](https://github.com/alesya-h/zenbook-duo-2024-ux8406ma-linux)
  (BSD-2-Clause) — the original `duo` script; command names stay deliberately
  compatible with it, and the libinput palm-rejection quirk comes from there.
- [Fmstrat/zenbook-duo-linux](https://github.com/Fmstrat/zenbook-duo-linux)
  (GPL-3.0) — behavioural reference only; no code from it is or may be copied
  here (license incompatibility with MIT).

Kernel-derived constants (USB ids, the HID report bytes from `hid-asus.c`)
are facts, not code. History before September 2026 is in
[JowiAoun/dome](https://github.com/JowiAoun/dome), where this was built.
