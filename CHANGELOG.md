# Changelog

Every release of linux-on-zenbook-duo, newest first. CI writes this file from
[`changelog.d/`](changelog.d/README.md) after each merge; do not edit it by
hand. `duo version` prints the release you have.

## 0.17.1 — 2026-12-12

### Matching the two screens' brightness lasts past the next key press

- after the bottom screen comes on, both screens are set to the same level
  and GNOME is then made to look at both screens again, so its brightness
  keys and slider move them together from that level; before, GNOME kept
  the old difference between them, or left the bottom screen out entirely,
  and the next key press brought the mismatch back
- the match now waits 2 s for the screens to settle and tries 4 times, so it
  no longer falls back to a direct backlight write GNOME never hears of
- a failed match now says why in the watch-displays journal

## 0.17.0 — 2026-12-11

### F11 can turn the touchpad on and off

- a new switch on Settings → Extras makes F11 turn the touchpad on and off,
  with a popup, instead of opening the emoji picker (`F11_TOUCHPAD`, off by
  default; `duo touchpad toggle` by hand). It is the same setting as GNOME's
  Mouse & Touchpad switch. Not yet run on the laptop

## 0.16.2 — 2026-12-07

### The bottom screen keeps up with the top one after a resume

- the bottom panel's brightness slider is now checked again after every
  resume and monitor change, not only when the panel switches on: GNOME can
  tie it to the top panel's backlight then too, after which the brightness
  keys dimmed the top screen alone and the bottom one stayed bright
- when that check finds the slider tied to the wrong panel, it also sets the
  bottom panel to the top panel's level, since it missed every change made
  while it was tied

## 0.16.1 — 2026-12-01

### Fixes

- a remembered layout with a monitor to the left of or above the laptop
  (or the two panels side by side) now comes back as you arranged it.
  watch-displays rebuilt every remembered layout with the panels stacked at
  the left edge, so on each hotplug it moved such a monitor under the laptop
  right after GNOME had restored it correctly, and then remembered that.
  A restore that fails is retried instead of recording GNOME's fallback over
  the remembered layout. Tested against the layout maths; not yet run on the
  laptop

## 0.16.0 — 2026-11-25

### The keyboard light starts off on Bluetooth and dims over time

- detached, the keyboard's light now starts off every time the keyboard
  connects; F4 turns it on for that connection, and docked the light comes
  back at your usual level as before
- a lit light on Bluetooth steps one level dimmer every 10 minutes until it
  is off, and F4 starts the count again
- measured on the keyboard: the light uses about 29 % of its battery an hour,
  against about 1 % an hour without it
- `KB_BACKLIGHT_BT_DARK` (1) and `KB_BACKLIGHT_DIM_MINUTES` (10, 0 = never)
  turn either part off, also from `duo gui`

## 0.15.4 — 2026-11-25

### The keyboard battery reading is no longer marked "unconfirmed"

- a Bluetooth capture showed the keyboard's own report carries the same
  percentage as its standard battery reading, and its charging flag was
  set while a cable was plugged in, so `duo gui` and `duo` drop the word

## 0.15.3 — 2026-11-25

### The keyboard low-battery warning stays quiet while it charges

- no popup while the keyboard sits on the pogo pins, which charge it
- no popup while the keyboard's own status report says it is charging,
  as long as the level is not falling: that report's charging flag is
  still a guess, so a level that drops warns anyway

## 0.15.2 — 2026-11-16

### Fixes

- the brightness keys move the bottom screen again after it comes on with an
  external monitor connected. GNOME could tie the bottom screen's slider to
  the top screen's backlight while the panel was still switching on, so the
  sliders moved and the bottom screen did not. Whenever the bottom screen
  comes on, `watch-displays` now checks which backlight GNOME drives and, if
  it is the wrong one, re-applies the layout as it is so GNOME looks again.
  `duo brightness check` does the same by hand. Re-applying the layout fixed
  it on the laptop (2026-11-16); the automatic check is not yet run there

## 0.15.1 — 2026-11-09

### Fixes

- F7 opens the terminal again. The check that told it from a typed Super+P
  relied on F7 sending both keys in one report, which a timed capture showed
  it does not: it sends the same reports a hand does, only faster. watch-fn
  now calls a P that follows Super within 30 ms F7 (measured on Bluetooth:
  under 9 ms for F7, 67 ms or more by hand); restart it with
  `systemctl --user restart duo-watch-fn` after updating
- the Zenbook Duo GNOME Shell extension now loads on GNOME 50 (Ubuntu
  26.04). GNOME refused it because its list of supported versions stopped
  at 49, so F8's window swap, the Fn-key popups and the Super+P display
  switcher did nothing there. Run `duo swap-screens --enable` (or
  `./install.sh`), then log out and back in

## 0.15.0 — 2026-11-09

### Super+P is the display switcher again; only F7 opens a terminal

- F7 types Super+P, so binding F7 to a terminal also took Super+P away from
  GNOME's display switcher. `watch-fn` now tells them apart (F7 sends Super
  and P in one keyboard report; a hand sends Super first): F7 opens the
  terminal, a Super+P typed by hand raises GNOME's switcher, through the
  Zenbook Duo GNOME Shell extension
- to get it on an existing install: `./install.sh` again, or
  `duo hotkeys apply`, `duo swap-screens --enable` and
  `systemctl --user restart duo-watch-fn`, then log out and back in
- written from the 2026-10-30 capture, not yet run on the laptop; over
  Bluetooth F7 may still raise the switcher until that is checked

## 0.14.0 — 2026-10-31

### Battery Care Mode is a switch, as in MyASUS

- the window's Battery Care Mode is now on or off instead of a number to
  type: on stops charging at 80 %, off charges to 100 %. It is applied at
  once and kept across reboots (it turns the bat-limit login re-apply on).
  A limit set by hand with `duo config set BATTERY_LIMIT` still works and
  shows as on, with its number

### Fn+F's fan mode no longer moves GNOME's Power Mode

- the fan mode (Standard, Whisper, Performance) and GNOME's Power Mode are
  now two separate settings, as MyASUS's fan mode and Windows' power mode
  are: the system install starts power-profiles-daemon with
  `--block-driver=platform_profile`, so Power Mode only sets the CPU's
  energy preference and the fan mode is Fn+F's alone.
  `--no-separate-fan` links them again. Seen linked on the laptop
  (Ubuntu 26.04.1, daemon 0.30); the separation is not yet run on it

## 0.13.0 — 2026-10-31

### home-manager can set F7 and F8

- `zenduo.f7Terminal` and `zenduo.f8DarkMode` are new home-manager options,
  so F7 opening a terminal and F8 switching dark mode (or swapping windows)
  can be set declaratively like every other setting. `f7Terminal` defaults
  on and binds Super+P at activation, as `./install.sh` does. Not yet run
  under home-manager on the laptop
- the README and install guides now clone this repository rather than the
  one it was forked from

## 0.12.0 — 2026-10-31

### The window looks and is arranged like MyASUS

- `duo gui` (F12) has MyASUS's sidebar: Home, Device Settings, System
  Diagnosis, System Update and Settings, plus Screens for what ScreenXpert
  does. Device Settings has its three tabs, Power & Performance, Audio &
  Visual and Input Device Settings, with each setting as a card
- what MyASUS has and this project does not (Quick setting, Instant
  Full-Charge, Sleep Assistant, Memory Allocated to GPU, noise cancelling,
  Splendid, OLED Care, the ambient-light keyboard backlight, firmware
  updates, ASUS's own cloud pages) is shown greyed with the reason
- old `duo gui --page` names still work; `--page device/input` picks a tab
- run under a virtual display, not yet on the laptop

### Popups for Fn+Esc and Fn+F, and Fn+F sets only the fan mode

- Fn+Esc and Fn+F show GNOME's own popup ("Fn lock on", "Fan mode:
  Whisper"), as MyASUS shows one. The GNOME Shell extension that swaps the
  screens draws it and is renamed `duo@zenduo.github.io`; the installer
  replaces the old one
- Fn+F now sets only the BIOS fan mode (`duo fan-profile`, through the root
  helper's new `thermal` verb), as MyASUS does, instead of a
  power-profiles-daemon profile, which also changed the CPU's energy
  preference. Run `sudo ./install.sh --system` once for the helper
- Fan Profile and Function key are radio lists on Device Settings, as in
  MyASUS
- not yet run on the laptop

## 0.11.0 — 2026-10-31

### Overview shows the laptop and keyboard battery, and warns when the keyboard runs low

- `duo gui` and `duo` show the laptop battery and whether it is charging,
  from `BAT0` in sysfs
- they also show the detachable keyboard's battery and charging state, from
  a kernel battery node or UPower if either has one, otherwise from the
  keyboard's own `5a 3d` status report. That report's meaning is a guess
  (it matched Windows at 99 %), so the row says "unconfirmed". Not yet run
  on the laptop. "unknown" while the keyboard is not connected
- `watch-fn` pops up a warning as the keyboard battery drops to 20, 10, 5
  and 1 %, once per level, and not while the kernel or UPower says it is
  charging

## 0.10.0 — 2026-10-31

### Releases, a version per merge, and `duo version` on a checkout

- every merge that changes what the project does is now a release: CI writes
  its `CHANGELOG.md` section, bumps `VERSION`, tags `vX.Y.Z` and publishes a
  GitHub release with the same notes, so `duo report` names a version you
  can look up
- on a git checkout (`./install.sh --dev`), `duo version` and `duo doctor`
  add how far the code is past that release, for example `0.10.0+3.g1a2b3c4`,
  and `.dirty` for uncommitted edits

### An Extras tab for what Windows does not do

- `duo gui` moves F7 opens a terminal, F8 switches dark mode and the dark
  style switch to their own tab, Extras, so the Settings page only holds
  what copies the laptop's Windows behaviour
- the window is a little wider so seven tabs keep their names
- with `F8_DARK_MODE=0`, F8 does what it does under Windows: it swaps the
  windows between the two panels (`duo swap-screens`). Wayland lets only
  GNOME Shell move windows, so the installer adds a small extension,
  `swap-screens@zenduo.github.io`, that runs from the next login. Not yet
  run on GNOME

### Fn-lock, the mic-mute light and Fn+F, as MyASUS does them

- Fn+Esc now swaps the F-row: `watch-fn` sends the same report MyASUS sends
  (`duo fn-lock`), remembers the choice and re-sends it after dock, undock
  and resume
- F9's light follows the microphone's mute state (`duo mic-led`)
- Fn+F steps the power profile, in MyASUS's order: balanced, power-saver,
  performance
- all three copy what a Windows capture showed (docs/HARDWARE.md, "What
  MyASUS does") and have not been run on Linux yet

### A kit for watching the ASUS software on Windows

- `windows/` holds Python scripts to run on the Windows partition: they log
  the BIOS calls and keyboard reports MyASUS makes, the USB traffic, the WMI
  calls and the speaker response, cut by what you did, and `analyze.py` turns
  that into Linux equivalents. Read only, apart from one guarded test command.
  docs/WINDOWS-RE.md is the guide and lists what is still guesswork. Not yet
  run on Windows
- `py capture.py --scenario keyboard-docked` runs all of it in one window and
  walks the steps in colour, one key press or click each, with the event
  stream in `events.log` instead of on screen. The keyboard is captured in
  two runs, docked and on Bluetooth, and each step waits until Windows sees
  the keyboard in the right place
- `capture.py` also reads the BIOS settings after every step and prints the
  one the step changed, old and new value, so the fan-profile and battery
  recipe needs no separate before/after commands. `atk_query.py --save NAME`
  and `--compare NAME` cover the one setting that needs a restart
- in any step, `r` goes back and redoes the step before; `--steps 4-6` (with
  `--list-steps` to see the numbers) runs only some steps again

### The keyboard light goes dark when you stop typing on Bluetooth

- detached, the keyboard's light stayed on until you turned it off, and the
  keyboard needed charging several times a day. `watch-fn` now turns it off
  after 30 s without a key press and brings your level back on the next key,
  as Windows does (`KB_BACKLIGHT_IDLE_OFF`; 0 = never). Docked, it stays lit
- Settings → Brightness and keyboard light → "Keyboard light off when idle"
  picks the delay from a list
- `duo kb-backlight --apply N` sets a level without remembering it

### F7 and F8 swapped; the window is quieter and easier to read

- F7 now opens a terminal and F8 toggles dark mode (`F7_TERMINAL`,
  `F8_DARK_MODE`; the old `F7_DARK_MODE` and `F8_TERMINAL` lines are
  ignored). `./install.sh` moves the GNOME shortcut and removes the old one;
  `duo terminal` is the new command F7 runs
- the window no longer pops up "ok" after every click; only failures do
- Settings speaks plainly: each setting has a title and a sentence for
  someone who has not read the code (the conf key is the tooltip), grouped as
  Screens, Keyboard shortcuts, Brightness and keyboard light, Battery
- Logs and Doctor have Copy buttons; an About page, a tab like the others,
  and a link under Overview lead to the repository

### A window for everything, opened with F12

- `duo gui` opens a GNOME window (GTK 4 + libadwaita) with the screen's
  contents: the machine at a glance, panel sets, Win+P layouts, brightness,
  dark style and keyboard backlight; every feature with an on/off switch and
  a restart button; every knob; the journal; the doctor. It acts only through
  duo-cli, like the screen
- F12, the MyASUS key, opens it and closes it again when it has focus
  (`F12_GUI`). `watch-fn` expects the vendor code `5a 86`, the one mainline
  hid-asus names the MyASUS key; it is not yet captured on this unit
- the installer installs the window's dependencies and a launcher, so it is
  in the app grid as "Zenbook Duo"
- the installer now restarts a running `duo-*` daemon that started before the
  code it runs was installed. An update used to leave the daemons on the old
  code until the next login, which looked like the update had not happened
- switching `F7_DARK_MODE` in the screen or the window now moves GNOME's
  shortcut too (`duo hotkeys apply` / `remove`); before, the knob was only
  read by the installer
- the Nix package's typelib path pointed at glib's `bin` output, which has no
  typelibs; it now uses each library's `lib`/`out` output

### The bottom panel's brightness is matched through GNOME after undocking

- undocking copied the top panel's backlight to the bottom one through
  sysfs. GNOME 50 keeps its own level per panel and applies the brightness
  slider on top, so the bottom panel kept a lower level of its own and the
  brightness keys dimmed both by the same factor without ever bringing them
  together. It looked like the keys only changed the top panel. The match
  now goes through Mutter (`duo brightness match`), with the sysfs copy as
  the fallback

### A panel switched back on keeps its remembered scale

- undocking, `duo both`, `duo toggle` and the second-screen key turned the
  bottom panel on at Mutter's preferred scale (166% on this panel), because
  a panel that is off has no scale on screen to copy. The 166% was then
  remembered too. They now take the scale, rotation and mode the remembered
  layout has for it

### Docking no longer erases the layout you chose undocked

- docked and undocked are the same monitor set to GNOME (the bottom panel
  stays connected under the keyboard), so there is one remembered layout for
  both. `watch-displays` recorded the docked screen as it was, bottom panel
  off, and that replaced the stacked layout chosen without the keyboard on
  the panel. The next boot undocked could not bring that layout back
- while docked, the bottom panel is now remembered as it last was (scale,
  rotation, mode), stacked under the top panel. Everything else still comes
  from the screen. A docked boot lights it for a moment before the dock
  policy turns it off, as it already did after a layout chosen undocked
- `monitors.xml` entries keep `<layoutmode>` and `<colormode>`, and lookups
  prefer the entry for the layout mode in use. Before, every entry written
  lost its layout mode, so GNOME loaded it under both modes, and a stale
  "physical" twin could be read back as the remembered layout

### Brightness keys work on GNOME 49 and later

- GNOME 49 moved backlight control from gnome-settings-daemon into Mutter and
  removed `org.gnome.SettingsDaemon.Power.Screen`. `watch-fn` still called it
  and threw the error away, so on Ubuntu 26.04 (GNOME 50) the keys were read
  and logged but the brightness never changed
- when that call fails, `watch-fn` presses a real brightness key on a
  virtual keyboard (`/dev/uinput`), so GNOME Shell handles it exactly like a
  built-in key: its slider moves, both panels follow and the brightness
  pop-up appears. Nothing on D-Bus does that: GNOME Shell shows neither the
  pop-up nor the slider change for a backlight set through Mutter
- the udev rules now give the user at the seat write access to `/dev/uinput`
  (`sudo ./install.sh --system`). Without it the keys fall back to setting
  both panels through Mutter's `SetBacklight`, with no pop-up
- the same step is available as `duo brightness up|down`

### `duo` is a screen now; the command line is `duo-cli`

- `duo` opens a curses screen (python3 as Ubuntu ships it, nothing else) with
  six views: an overview of the machine and the daemons, the services with
  their restart counts, exit codes and per-unit errors and the keys to
  enable, disable, restart, start and stop them, the settings edited in
  place, the displays with the layout verbs, the doctor, and the journal live
  with per-unit and errors-only filters plus the kernel's Duo lines. Every
  action is a `duo-cli` or `systemctl --user` command and the screen shows
  what it printed
- the bash CLI is `duo-cli`; `duo <command>` still runs it, so scripts, the
  units and the second-screen key keep working. The units, the installer,
  the Nix package and the home-manager module name `duo-cli` directly
- `duo --snapshot [view] [WxH]` prints one frame as text, which is what CI
  and a bug report use

### Sound survives an app that asks for a tiny buffer

- PipeWire sizes the whole graph, the sound device included, from the smallest
  buffer any one client asks for. Roblox asks for 240 frames, the SOF pipeline
  underruns, and PipeWire 1.0.5 cannot reset it from its recovery path. So the
  device stops producing cycles and every other stream goes silent with it,
  browser video included. Thirteen episodes in one day, the longest 167 minutes
- a floor under the buffer prevents it, on by default
  (`zenduo.audioBufferFloor`, `./install.sh --no-audio-buffer-floor` to skip).
  The floor is PipeWire's own default quantum, so nothing runs with a smaller
  buffer than it already did, and Roblox still gets sound at 21 ms of latency
  instead of the 5 ms it asked for. Turn it off for recording or DAW work
- clearing a wedge that has already happened no longer costs the clients their
  streams: `pw-metadata -n settings 0 clock.min-quantum 1024` re-opens the
  device, where restarting PipeWire takes Wine and FMOD clients down with it

### Fixes

- The screen's Recent problems no longer fills up with `unmapped-0x3d`. A key
  code with nothing bound to it is logged once per run of `watch-fn` (0x3d
  arrived 41 times in one day, probably a status report from the keyboard),
  and an unbound key no longer counts as a problem
- Over Bluetooth, `kb_init` and `kb_backlight` say a write is unconfirmed
  instead of "oobe-disable 4/4" and "sent": there the ioctl succeeds even when
  the keyboard refuses the write, and bluetoothd logged 4 to 6 refusals on
  every reconnect
- With EasyEffects 8 the speaker preset goes where 8 reads it,
  `~/.local/share/easyeffects/output`, both from the home-manager module and
  from `duo speaker-dsp install`. The module put it in 7's place, 8 failed to
  move the read-only file there on every start, and the speakers ran on a
  copy from 2026-09-05 that no later change to the chain would have reached
- Touching the bottom screen acts on the bottom screen. GNOME guessed the
  mapping and sent both panels' touch to the top one: the panels are the same
  size, and Mutter calls only one of them the laptop panel. `duo-watch-displays`
  now writes GNOME's setting for each panel's finger and pen once when it
  starts (`TOUCH_MAPPING`, `zenduo.touchMapping`), with the connector name,
  since both panels report the same EDID. `duo set-tablet-mapping` does it by
  hand and now pairs the controllers by ACPI name, so a unit with other
  product ids works too; `--show`, `--identify` and `--reset` are new, and
  `duo doctor` says whether it is in place
- Bluetooth earbuds no longer drop to mono phone quality for every app when
  Discord or a browser opens the microphone: WirePlumber's headset autoswitch
  is off (`zenduo.bluetoothStereo`, `./install.sh --no-bluetooth-stereo` to
  keep Ubuntu's behaviour). `duo doctor` and the Overview name a device that
  is on the headset profile
- `duo audio` says what plays where and which profile a Bluetooth headset is
  on; `duo audio stereo` and `duo audio headset` switch it (and read it back),
  `duo audio profiles` lists every profile. `B` on the screen's Overview does
  the same
- PipeWire keeps its realtime priority when the login beats rtkit: a drop-in
  makes pipewire, pipewire-pulse and wireplumber wait for it
  (`zenduo.audioRealtime`), and `./install.sh --user` grants the priority to
  the loops running now
- `c` in the screen's Logs clears the view: it hides every line showing there
  and under Recent problems, and `C` brings them back. It used to clear the
  filter, which looked like nothing happened. Nothing is deleted; the journal
  belongs to journald and duo only reads it
- the rest of the screen's keys: a box scrolls to its last line (a wrapped
  line takes several rows, so the help and a long failure stopped part way),
  PgUp and PgDn step the list that is really on screen, Overview's problem
  list takes the arrow keys and Enter, `l` there opens the same lines in Logs,
  space edits any setting and not only a 0/1 one, and Services says where a
  system unit's journal is instead of switching to an empty Logs view
- the screen stops asking Mutter for the display state once you leave the
  Displays view, and copying the journal while the follower appends to it can
  no longer raise
- Ctrl-C leaves the screen the way `q` does, instead of printing a traceback
  over the terminal it just restored
- `watch-fn` no longer reports "media keys are dead" while the keyboard is
  re-enumerating: it waits for the node set to hold still before sending the
  handshake, names a set that vanished under it, and only raises the alarm
  from the third failed attempt (the first ones after a dock routinely fail
  until the udev rule lands)
- `watch-displays` pushes the login screen layout to a missing or outdated
  root helper once, then leaves it alone until the helper file changes,
  instead of one journal line and one sudo call per layout change
- `duo-cli doctor` and the amp reporter no longer call the speaker amps
  "clean" when the kernel journal is not readable; doctor's kernel log scan
  now reads the journal when `dmesg` is root-only
- the layout memory no longer logs "remembered" and pushes the login screen
  on every settle when the stored entry carries a `maxbpc` or presentation flag
- `watch-displays` keeps its MonitorsChanged subscription after a D-Bus
  failure made it replace the Mutter proxy
- `duo-cli config set` accepts a value with a slash
- `./install.sh --help` and `./uninstall.sh --help` print the header only
- `duo-cli --help` exits 0; `fn-probe` keeps its copy under
  `~/.local/state/zenduo` instead of a fixed name in `/tmp`

### The display layout is remembered, the way Windows remembers it

- the layout is recorded per set of connected monitors and restored by GNOME
  itself before anything is drawn, so opening the lid comes back to the
  screens, positions, scales and primary you last used with those monitors —
  and the lock screen appears on the right one. It goes into GNOME's own
  `~/.config/monitors.xml` (`lib/monitors_xml.py`), which Mutter wrote only
  for Settings' "Keep changes" before this, so a Super+P layout was forgotten
  as soon as the connectors were re-probed. Nothing is re-applied, so there is
  no flicker and no "Keep display settings?" countdown
- the login screen gets the same layouts, through a new validated root-helper
  verb, so the password prompt is no longer stuck on the laptop panel. The
  greeter's own file is kept as `monitors.xml.zenduo-backup` and restored by
  `./uninstall.sh --system`
- `duo layout [show|laptop|external|extend|mirror|cycle|remember|forget|login]`
  — the four Win+P layouts in Windows' cycle order, and what is remembered
- new knobs `REMEMBER_LAYOUT` and `LOGIN_SCREEN_LAYOUT`, home-manager options
  `rememberLayout` and `loginScreenLayout`, both on by default
- plugging a monitor in or out now retires a manual display override, like
  docking does
- `duo apply-displays` also refreshes what is remembered
- `duo status` and `duo doctor` report the layout memory

- `duo status`, `duo doctor` and `watch-fn` report a docked keyboard whose USB
  link enumerated but failed to configure (`can't set config #1, error -71`;
  seen 2026-09-05) and say to re-seat it; `watch-fn` no longer goes silent
  when the keyboard vanishes
- `watch-fn`: mic-mute (`5a 7c`, via `wpctl`) and emoji (`5a 7e`, via
  `ibus emoji`), mapped from their hid-asus codes — keycaps to be verified
- `duo log` now shows the daemons: every unit logs under the `zenduo`
  identifier and nothing is logged twice (units from before this need a
  re-install or `home-manager switch`; `duo log` follows the old identifier too)
- `sudo ./install.sh --dry-run` no longer runs the user half for real, and
  `--battery-limit`, `--speaker-dsp`, `--prefix` and the `--watch-*` switches
  reach it
- `./install.sh --user` stands down on a home-manager machine instead of
  writing units beside the module's; `bat-limit` is no longer re-enabled on
  every run
- `./uninstall.sh --prefix` without a value is a usage error
- CI: the SIGPIPE demonstration accepts exit 1 (GitHub's runners ignore
  SIGPIPE), so the workflow can pass; `actions/checkout@v5`

## 0.9.0 — 2026-09-05

Extracted from [JowiAoun/dome](https://github.com/JowiAoun/dome) after six
weeks of daily use, with the history of every Duo file carried over.

New since the dotfiles era:

- `./install.sh` / `./uninstall.sh`: a standalone install with no Nix and no
  `user-config.nix`, `--dry-run`, `--dev`, feature flags for every system
  piece; distro detection for apt, dnf and pacman
- `~/.config/zenduo/zenduo.conf` and `duo config`, `duo features`,
  `duo enable`, `duo disable`, `duo report`, `duo version`
- `duo speaker-dsp`: the EasyEffects chain as one Python definition used by
  both the Nix module and the plain install; the committed preset is generated
  from it and tested against it
- `DOCK_POLICY` and `KB_BACKLIGHT_RESTORE` knobs
- a Nix flake: `packages.zenduo` (runs with `nix run`) and
  `homeManagerModules.default` with `package`, `repoPath`, `dockPolicy`,
  `kbBacklightRestore`, `writeConfig` options
- `duo doctor` reports the model, kernel ≥ 6.11, PyGObject, amp state and
  the install state; the layout maths no longer needs PyGObject to import
- tests (bash + python) and CI (shellcheck, dry runs, unit tests with and
  without PyGObject, `nix flake check`, gitleaks)
- documentation: README, the A–Z plan, HARDWARE, FEATURES, DESIGN, the
  dual-boot install guide

Unchanged, and still the point: the dock policy, the keyboard handshake and
media keys, the backlight, the battery limit, the touchpad quirk, the PSR fix,
the amp reporter — all as verified on hardware in July 2026.
